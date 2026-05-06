from fastapi import APIRouter, Depends, HTTPException, File, UploadFile, Form
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime
from sqlalchemy.orm import joinedload
import shutil, os, time, numpy as np, cv2
from services.opencv_service import score_combine, extraire_texte_ocr
from database import get_db
from models import Bagage, Detection, Notification, DispositifDetection, Passager
from schemas import DetectionCreate, DetectionOut, NotificationOut
from dependencies import get_current_passager
from websocket_manager import manager
from services.notification_service import notifier_passager
from pydantic import BaseModel

router = APIRouter(prefix="/detections", tags=["Détections"])

UPLOAD_DETECTIONS = "uploads/detections"
os.makedirs(UPLOAD_DETECTIONS, exist_ok=True)



class AnomalieRequest(BaseModel):
    type: str = "identification_incorrecte"
    description: str = ""



def sauvegarder_photo(photo, nom_fichier):
    os.makedirs(UPLOAD_DETECTIONS, exist_ok=True)
    chemin = os.path.join(UPLOAD_DETECTIONS, nom_fichier)
    with open(chemin, "wb") as f:
        shutil.copyfileobj(photo.file, f)
    return chemin


def analyser_couleur(img):
    """Détecte la couleur dominante d'une image BGR."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    gris = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    luminosite = np.mean(gris)
    saturation = np.mean(hsv[:, :, 1])

    if luminosite < 55:
        return "noir"
    if luminosite > 195 and saturation < 40:
        return "blanc"
    if saturation < 45:
        return "gris"

    couleurs = {
        "rouge":  ([0,   100, 100], [10,  255, 255]),
        "bleu":   ([100, 100, 100], [130, 255, 255]),
        "vert":   ([40,  100, 100], [80,  255, 255]),
        "jaune":  ([20,  100, 100], [35,  255, 255]),
        "orange": ([10,  100, 100], [20,  255, 255]),
        "violet": ([130, 100, 100], [160, 255, 255]),
    }
    meilleure = ("inconnu", 0)
    for nom, (bas, haut) in couleurs.items():
        masque = cv2.inRange(hsv,
            np.array(bas, dtype=np.uint8),
            np.array(haut, dtype=np.uint8))
        score = cv2.countNonZero(masque)
        if score > meilleure[1]:
            meilleure = (nom, score)
    return meilleure[0]


def crop_bagage_yolo(chemin_image: str):
    """Tente un crop YOLO sur le bagage, sinon retourne l'image entière."""
    try:
        from ultralytics import YOLO
        model = YOLO("yolov8s.pt")
        img = cv2.imread(chemin_image)
        results = model(img, verbose=False)[0]

        CLASSES_BAGAGES = ["suitcase", "backpack", "handbag"]
        meilleure_box = None
        meilleure_conf = 0

        for box in results.boxes:
            cls_id = int(box.cls[0])
            nom = model.names[cls_id]
            conf = float(box.conf[0])
            print(f"[YOLO] Détecté: {nom} — conf: {conf:.2f}")
            if conf > 0.30 and conf > meilleure_conf:
                meilleure_conf = conf
                meilleure_box = box

        if meilleure_box is not None:
            x1, y1, x2, y2 = map(int, meilleure_box.xyxy[0])
            crop = img[y1:y2, x1:x2]
            _, buf = cv2.imencode(".jpg", crop)
            print(f"✅ Crop YOLO — conf: {meilleure_conf:.2f}")
            return buf.tobytes(), True
        else:
            print("⚠️  Pas de bagage YOLO — image entière utilisée")
            with open(chemin_image, "rb") as f:
                return f.read(), False

    except Exception as e:
        print(f"⚠️  YOLO échoué : {e}")
        with open(chemin_image, "rb") as f:
            return f.read(), False


def analyser_avec_yolo(chemin_image):
    resultats = {"couleur": None, "objets": []}
    try:
        img = cv2.imread(chemin_image)
        if img is None:
            return resultats

        resultats["couleur"] = analyser_couleur(img)

        from ultralytics import YOLO
        model = YOLO("yolov8n.pt")
        results = model(img, verbose=False)[0]

        TRADUCTION = {
            "tie": "cravate", "umbrella": "parapluie",
            "handbag": "sac à main", "backpack": "sac à dos",
            "suitcase": "valise", "lock": "cadenas",
            "scarf": "écharpe", "hat": "chapeau",
            "sports ball": "balle", "bottle": "bouteille"
        }

        objets = []
        for box in results.boxes:
            cls_id = int(box.cls[0])
            nom = model.names[cls_id]
            conf = float(box.conf[0])
            if conf > 0.4:
                traduit = TRADUCTION.get(nom, nom)
                if traduit not in objets:
                    objets.append(traduit)

        resultats["objets"] = objets

    except Exception as e:
        print(f"YOLO non disponible : {e}")

    return resultats

def verifier_tour_complet(db, bagage_id: int, id_dispositif_actuel: int) -> bool:
    """
    Retourne True si le bagage repasse par la caméra début (position_x=0)
    après avoir été vu par toutes les autres caméras du tapis.
    """
    dispositif_actuel = db.query(DispositifDetection).filter(
        DispositifDetection.id == id_dispositif_actuel
    ).first()

    if not dispositif_actuel or dispositif_actuel.position_x is None:
        return False

    id_tapis = dispositif_actuel.id_tapis

    
    tous_dispositifs = db.query(DispositifDetection).filter(
        DispositifDetection.id_tapis == id_tapis,
        DispositifDetection.position_x != None
    ).order_by(DispositifDetection.position_x).all()

    if len(tous_dispositifs) < 2:
        return False

    premier = tous_dispositifs[0]

   
    if dispositif_actuel.id != premier.id:
        return False

    
    detections_precedentes = db.query(Detection).filter(
        Detection.id_bagage == bagage_id
    ).all()

    dispositifs_deja_vus = set(d.id_dispositif for d in detections_precedentes)
    ids_autres_cameras   = set(d.id for d in tous_dispositifs) - {premier.id}

    tour_complet = ids_autres_cameras.issubset(dispositifs_deja_vus)

    if tour_complet:
        print(f"⚠️  [TOUR COMPLET] Bagage {bagage_id} a fait un tour complet !")

    return tour_complet
async def creer_detection_et_notifier(
    db, bagage, id_dispositif, confiance, type_detection,
    chemin_photo=None, infos_yolo=None
):
    dispositif = db.query(DispositifDetection).filter(
        DispositifDetection.id == id_dispositif
    ).first()
    if not dispositif:
        raise HTTPException(status_code=404, detail="Dispositif introuvable")
    if dispositif.actif == False:
        raise HTTPException(status_code=403, detail="Dispositif désactivé — détection ignorée")

    detection = Detection(
        id_bagage=bagage.id,
        id_dispositif=id_dispositif,
        confiance=confiance,
        image_capturee=chemin_photo,
        type=type_detection,
        date_heure=datetime.utcnow()
    )
    db.add(detection)
    db.flush()

    bagage.statut = "detecte"
    db.flush()

    emplacement = dispositif.emplacement
    tapis_num = dispositif.tapis.numero if dispositif.tapis else "?"

    message = (
        f"Votre bagage a ete detecte sur le tapis n{tapis_num} "
        f"a l'emplacement {emplacement}."
    )
    if confiance:
        message += f" Confiance : {round(confiance * 100)}%."
    if infos_yolo:
        if infos_yolo.get("couleur"):
            message += f" Couleur : {infos_yolo['couleur']}."
        if infos_yolo.get("objets"):
            message += f" Objets detectes : {', '.join(infos_yolo['objets'])}."

    notification = Notification(
        id_passager=bagage.id_passager,
        id_detection=detection.id,
        message=message,
        type="detection",
        statut_envoi="envoye"
    )
    db.add(notification)
    db.commit()
    db.refresh(detection)

    await manager.envoyer_notification(bagage.id_passager, {
        "type": "detection",
        "message": message,
        "bagage_id": bagage.id,
        "tapis": tapis_num,
        "emplacement": emplacement,
        "confiance": confiance,
        "detection_id": detection.id
    })

    
    passager_db = db.query(Passager).filter(
        Passager.id == bagage.id_passager
    ).first()

    if not passager_db:
        print(f"[notifier] Passager {bagage.id_passager} introuvable en base")
        return detection

    push_sub       = passager_db.push_subscription
    telephone      = getattr(passager_db, "telephone", None)
    email          = passager_db.email
    whatsapp_optin = getattr(passager_db, "whatsapp_optin", False)
    passager_id    = passager_db.id

    print(f"[DEBUG] push_subscription: {'OK ✅' if push_sub else 'VIDE ❌'}")
    print(f"[DEBUG] email: {email}")

    class PassagerData:
        pass

    passager_data                   = PassagerData()
    passager_data.id                = passager_id
    passager_data.push_subscription = push_sub
    passager_data.telephone         = telephone
    passager_data.email             = email
    passager_data.whatsapp_optin    = whatsapp_optin
    passager_data.notif_email       = getattr(passager_db, 'notif_email', True)
    passager_data.notif_whatsapp    = getattr(passager_db, 'notif_whatsapp', True)
    passager_data.notif_push        = getattr(passager_db, 'notif_push', True)

    
    notifier_passager(
        passager=passager_data,
        titre="BagTrack — Bagage détecté",
        corps=message
    )

    
    tour_complet = verifier_tour_complet(db, bagage.id, id_dispositif)
    if tour_complet:
        message_tour = (
            f"⚠️ Votre bagage a fait un tour complet du tapis n°{tapis_num} "
            f"sans etre recupere ! Presentez-vous immediatement au tapis."
        )
        notif_tour = Notification(
            id_passager=bagage.id_passager,
            id_detection=detection.id,
            message=message_tour,
            type="tour_complet",
            statut_envoi="envoye"
        )
        db.add(notif_tour)
        db.commit()

        await manager.envoyer_notification(bagage.id_passager, {
            "type":      "tour_complet",
            "message":   message_tour,
            "bagage_id": bagage.id,
            "tapis":     tapis_num,
        })

        notifier_passager(
            passager=passager_data,
            titre="⚠️ BagTrack — Bagage non recupere !",
            corps=message_tour
        )
        print(f"[TOUR COMPLET] Notification envoyée → passager {passager_id}")

    return detection




@router.post("/signaler-avec-photo")
async def signaler_avec_photo(
    code_barre: str = Form(...),
    id_dispositif: int = Form(...),
    confiance: float = Form(...),
    type: str = Form(...),
    photo: UploadFile = File(None),
    db: Session = Depends(get_db)
):
    bagage = db.query(Bagage).filter(
        Bagage.code_barre == code_barre,
        Bagage.statut != "recupere"
    ).first()

    if not bagage:
        print(f"[DETECT] Code {code_barre} : non trouvé ou déjà récupéré")
        raise HTTPException(status_code=404, detail="Bagage non trouvé")

    print(f"[DETECT] Code {code_barre} → passager_id={bagage.id_passager} ✅")

    chemin_photo = None
    if photo:
        nom = f"{code_barre}_{int(time.time())}.jpg"
        chemin_photo = sauvegarder_photo(photo, nom)

    detection = await creer_detection_et_notifier(
        db=db,
        bagage=bagage,
        id_dispositif=id_dispositif,
        confiance=confiance,
        type_detection=type,
        chemin_photo=chemin_photo
    )
    return detection




@router.post("/signaler-avec-yolo")
async def signaler_avec_yolo(
    code_barre: str = Form(...),
    id_dispositif: int = Form(...),
    confiance: float = Form(...),
    type: str = Form("code_barre_yolo"),
    photo: UploadFile = File(None),
    db: Session = Depends(get_db)
):
    bagage = db.query(Bagage).filter(
        Bagage.code_barre == code_barre,
        Bagage.statut != "recupere"
    ).first()

    if not bagage:
        print(f"[DETECT] Code {code_barre} : non trouvé ou déjà récupéré")
        raise HTTPException(status_code=404, detail="Bagage non trouvé")

    print(f"[DETECT] Code {code_barre} → passager_id={bagage.id_passager} ✅")

    chemin_photo = None
    infos_yolo = {}

    if photo:
        nom = f"{code_barre}_{int(time.time())}.jpg"
        chemin_photo = sauvegarder_photo(photo, nom)
        infos_yolo = analyser_avec_yolo(chemin_photo)
        print(f"YOLO → couleur: {infos_yolo.get('couleur')}, objets: {infos_yolo.get('objets')}")

        if bagage.couleur and infos_yolo.get("couleur"):
            if bagage.couleur.lower() in infos_yolo["couleur"].lower() or \
               infos_yolo["couleur"].lower() in bagage.couleur.lower():
                confiance = min(confiance + 0.05, 1.0)
                print(f"✅ Couleur confirmée : {infos_yolo['couleur']}")

    detection = await creer_detection_et_notifier(
        db=db,
        bagage=bagage,
        id_dispositif=id_dispositif,
        confiance=confiance,
        type_detection=type,
        chemin_photo=chemin_photo,
        infos_yolo=infos_yolo
    )
    return detection




@router.post("/signaler-visuel")
async def signaler_visuel(
    id_dispositif: int = Form(...),
    confiance: float = Form(0.75),
    type: str = Form("visuel"),
    photo: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    from services.opencv_service import extract_embedding

    nom = f"visuel_{int(time.time())}.jpg"
    chemin_photo = sauvegarder_photo(photo, nom)

    detected_bytes, bagage_yolo_trouve = crop_bagage_yolo(chemin_photo)
    detected_emb = extract_embedding(detected_bytes)

    img_complete = cv2.imread(chemin_photo)
    couleur_detectee = analyser_couleur(img_complete)
    print(f"[VISUEL] Couleur détectée: {couleur_detectee}")

    tous_bagages = db.query(Bagage).filter(
        Bagage.statut != "recupere",
        Bagage.embedding != None
    ).all()

    if not tous_bagages:
        os.remove(chemin_photo)
        raise HTTPException(status_code=404,
            detail="Aucun bagage enregistré avec reconnaissance visuelle")

   
    bagages_candidats = tous_bagages
    print(f"[VISUEL] Couleur détectée: {couleur_detectee} — recherche sur tous les bagages")

    # OCR extrait une seule fois sur la photo de détection
    with open(chemin_photo, "rb") as f:
        photo_bytes_detectee = f.read()
    texte_detecte = extraire_texte_ocr(photo_bytes_detectee)

    SEUIL_FIXE = 0.50
    bagage = None
    meilleur_score = 0.0

    def chercher_dans(liste_candidats):
        nonlocal bagage, meilleur_score
        import json
        for candidat in liste_candidats:
            embeddings_ref = []
            if candidat.embeddings_list:
                try:
                    liste = json.loads(candidat.embeddings_list)
                    embeddings_ref = [np.array(e, dtype=np.float32) for e in liste]
                except:
                    pass
            if not embeddings_ref and candidat.embedding:
                embeddings_ref = [np.frombuffer(candidat.embedding, dtype=np.float32)]
            if not embeddings_ref:
                continue

            texte_ref = getattr(candidat, 'texte_ocr', '') or ''
            score = score_combine(
                emb_detection=detected_emb,
                embeddings_ref=embeddings_ref,
                texte_ref=texte_ref,
                texte_detecte=texte_detecte,
                couleur_ref=candidat.couleur or '',
                couleur_detectee=couleur_detectee
            )
            print(f"[VISUEL] Candidat {candidat.id} → score: {score:.3f}")
            if score > meilleur_score:
                meilleur_score = score
            if score >= SEUIL_FIXE:
                bagage = candidat

    chercher_dans(bagages_candidats)

    if bagage is None and bagages_candidats != tous_bagages:
        print("[VISUEL] Pas trouvé avec filtre couleur → retry global")
        chercher_dans(tous_bagages)

    if not bagage:
        os.remove(chemin_photo)
        raise HTTPException(status_code=404,
            detail=f"Bagage non reconnu — score: {meilleur_score:.3f} < seuil: {SEUIL_FIXE}")

    print(f"[DETECT] Visuel → bagage_id={bagage.id}, passager_id={bagage.id_passager} ✅")

    detection = await creer_detection_et_notifier(
        db=db,
        bagage=bagage,
        id_dispositif=id_dispositif,
        confiance=float(meilleur_score),
        type_detection=type,
        chemin_photo=chemin_photo,
        infos_yolo={"couleur": couleur_detectee}
    )
    return {"code_barre": bagage.code_barre, "detection_id": detection.id}




@router.get("/notifications", response_model=List[NotificationOut])
def mes_notifications(
    db: Session = Depends(get_db),
    passager=Depends(get_current_passager)
):
    return db.query(Notification).filter(
        Notification.id_passager == passager.id
    ).order_by(Notification.date_envoi.desc()).all()


@router.post("/confirmer/{bagage_id}")
def confirmer_reception(
    bagage_id: int,
    db: Session = Depends(get_db),
    passager=Depends(get_current_passager)
):
    from models import Compte
    from datetime import timedelta

    bagage = db.query(Bagage).filter(
        Bagage.id == bagage_id,
        Bagage.id_passager == passager.id
    ).first()
    if not bagage:
        raise HTTPException(status_code=404, detail="Bagage introuvable")
    if bagage.statut == "recupere":
        raise HTTPException(status_code=400, detail="Déjà récupéré")

    bagage.statut = "recupere"

    
    compte = db.query(Compte).filter(Compte.id == passager.id_compte).first()
    if compte:
        compte.date_expiration = datetime.utcnow() + timedelta(hours=24)

    notification = Notification(
        id_passager=passager.id,
        message="Reception confirmee. Vos donnees seront supprimees sous 24h.",
        type="confirmation",
        statut_envoi="envoye"
    )
    db.add(notification)
    db.commit()
    return {"message": "Bagage marqué comme récupéré"}


@router.post("/anomalie/{bagage_id}")
def signaler_anomalie(
    bagage_id: int,
    data: AnomalieRequest,
    db: Session = Depends(get_db),
    passager=Depends(get_current_passager)
):
    from models import Anomalie
    bagage = db.query(Bagage).filter(
        Bagage.id == bagage_id,
        Bagage.id_passager == passager.id
    ).first()
    if not bagage:
        raise HTTPException(status_code=404, detail="Bagage introuvable")

    anomalie = Anomalie(
        type=data.type,
        description=data.description,
        id_bagage=bagage_id,
        statut="ouvert"
    )
    db.add(anomalie)
    bagage.statut = "surveillance_active"
    db.commit()
    return {"message": "Anomalie signalée"}


@router.get("/photo/{detection_id}")
def get_photo_detection(detection_id: int, db: Session = Depends(get_db)):
    detection = db.query(Detection).filter(Detection.id == detection_id).first()
    if not detection or not detection.image_capturee:
        raise HTTPException(status_code=404, detail="Photo introuvable")
    if not os.path.exists(detection.image_capturee):
        raise HTTPException(status_code=404, detail="Fichier introuvable")
    return FileResponse(detection.image_capturee)
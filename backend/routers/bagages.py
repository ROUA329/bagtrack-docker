from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.orm import Session
from typing import List
from services.opencv_service import extract_embedding
import shutil, os
import numpy as np
import cv2
from database import get_db
from models import Bagage, Vol, PhotoBagage
from schemas import BagageCreate, BagageOut, VolCreate, VolOut, PhotoBagageOut
from dependencies import get_current_passager

router = APIRouter(prefix="/bagages", tags=["Bagages"])

UPLOAD_DIR = "uploads/bagages"
os.makedirs(UPLOAD_DIR, exist_ok=True)


@router.post("/vols", response_model=VolOut)
def creer_vol(data: VolCreate, db: Session = Depends(get_db)):
    vol = Vol(
        numero_vol=data.numero_vol,
        aeroport_depart=data.aeroport_depart,
        aeroport_arrivee=data.aeroport_arrivee
    )
    db.add(vol)
    db.commit()
    db.refresh(vol)
    return vol


@router.get("/vols", response_model=List[VolOut])
def lister_vols(db: Session = Depends(get_db)):
    return db.query(Vol).all()


@router.post("/enregistrer", response_model=BagageOut)
def enregistrer_bagage(
    data: BagageCreate,
    db: Session = Depends(get_db),
    passager=Depends(get_current_passager)
):
    existe = db.query(Bagage).filter(Bagage.code_barre == data.code_barre).first()
    if existe:
        raise HTTPException(status_code=400, detail="Ce code à barres est déjà associé à un bagage")

    vol = db.query(Vol).filter(Vol.id == data.id_vol).first()
    if not vol:
        raise HTTPException(status_code=404, detail="Vol introuvable")

    bagage = Bagage(
        code_barre=data.code_barre,
        couleur=data.couleur,
        forme=data.forme,
        id_passager=passager.id,
        id_vol=data.id_vol,
        statut="enregistre"
    )
    db.add(bagage)
    db.commit()
    db.refresh(bagage)
    return bagage


@router.post("/photos/{bagage_id}", response_model=List[PhotoBagageOut])
async def upload_photos(
    bagage_id: int,
    fichiers: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
    passager=Depends(get_current_passager)
):
    bagage = db.query(Bagage).filter(
        Bagage.id == bagage_id,
        Bagage.id_passager == passager.id
    ).first()
    if not bagage:
        raise HTTPException(status_code=404, detail="Bagage introuvable")

    dossier = os.path.join(UPLOAD_DIR, f"bagage_{bagage_id}")
    os.makedirs(dossier, exist_ok=True)

    angles = ["face", "dos", "cote_gauche", "cote_droit", "dessus", "dessous"]
    photos_creees = []
    nb_existantes = db.query(PhotoBagage).filter(
        PhotoBagage.id_bagage == bagage_id
    ).count()

    premiere_photo_chemin = None

    for i, fichier in enumerate(fichiers):
        extension = fichier.filename.split(".")[-1].lower()
        index = nb_existantes + i
        angle = angles[index] if index < len(angles) else f"photo_{index+1}"
        nom_fichier = f"{angle}.{extension}"
        chemin = os.path.join(dossier, nom_fichier)

        contenu = await fichier.read()
        with open(chemin, "wb") as f:
            f.write(contenu)

        if i == 0:
            premiere_photo_chemin = chemin

        url = f"/uploads/bagages/bagage_{bagage_id}/{nom_fichier}"
        photo_db = PhotoBagage(
            id_bagage=bagage_id,
            nom_fichier=nom_fichier,
            url=url,
            angle=angle
        )
        db.add(photo_db)
        photos_creees.append(photo_db)

    
    if premiere_photo_chemin:
        try:
            img = cv2.imread(premiere_photo_chemin)
            if img is not None:
                gris_img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
                luminosite = np.mean(gris_img)
                saturation = np.mean(hsv[:, :, 1])
                if luminosite < 110:
                    couleur_detectee = "noir"
                elif luminosite > 190 and saturation < 40:
                    couleur_detectee = "blanc"
                elif saturation < 55:
                    couleur_detectee = "gris"
                else:
                    couleurs = {
                         "rouge":  ([0,100,100],   [10,255,255]),
                         "bleu":   ([100,100,100], [130,255,255]),
                         "vert":   ([40,100,100],  [80,255,255]),
                         "jaune":  ([20,100,100],  [35,255,255]),
                         "orange": ([10,100,100],  [20,255,255]),
                         "violet": ([130,100,100], [160,255,255]),
                    }
                    meilleure = ("inconnu", 0)
                    for nom, (bas, haut) in couleurs.items():
                        masque = cv2.inRange(hsv,
                                             np.array(bas, dtype=np.uint8),
                                             np.array(haut, dtype=np.uint8))
                        score = cv2.countNonZero(masque)
                        if score > meilleure[1]:
                            meilleure = (nom, score)
                    couleur_detectee = meilleure[0]

                if couleur_detectee != "inconnu":
                    bagage.couleur = couleur_detectee
                    print(f"✅ Couleur détectée : {couleur_detectee}")
                
                try:
                    gris_forme = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                    _, thresh = cv2.threshold(gris_forme, 127, 255, cv2.THRESH_BINARY)
                    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                    if contours:
                        contour = max(contours, key=cv2.contourArea)
                        x, y, w, h = cv2.boundingRect(contour)
                        ratio = w / h if h != 0 else 1
                        if ratio > 1.3:
                            bagage.forme = "horizontale"
                        elif ratio < 0.7:
                            bagage.forme = "verticale"
                        else:
                            bagage.forme = "rectangulaire"
                        print(f"✅ Forme détectée : {bagage.forme}")
                except Exception as e:
                    print(f"Forme non détectée : {e}")

        except Exception as e:
            print(f"Analyse couleur échouée : {e}")

    db.commit()
    for p in photos_creees:
        db.refresh(p)
    
    if premiere_photo_chemin:
        import threading
        def ocr_background():
            try:
                with open(premiere_photo_chemin, "rb") as f:
                    content_ocr = f.read()
                from services.opencv_service import extraire_texte_ocr
                texte = extraire_texte_ocr(content_ocr)
                if texte:
                    from database import SessionLocal
                    db2 = SessionLocal()
                    try:
                        b = db2.query(Bagage).filter(Bagage.id == bagage_id).first()
                        if b:
                            b.texte_ocr = texte
                            db2.commit()
                            print(f"[OCR] Texte enregistré : '{texte}'")
                    finally:
                        db2.close()
            except Exception as e:
                print(f"[OCR] Erreur background : {e}")
        
        threading.Thread(target=ocr_background, daemon=True).start()

  
    try:
        toutes_photos = db.query(PhotoBagage).filter(
            PhotoBagage.id_bagage == bagage_id
        ).all()
        embeddings = []
        for photo in toutes_photos:
            chemin_photo = os.path.join(UPLOAD_DIR, f"bagage_{bagage_id}", photo.nom_fichier)
            if not os.path.exists(chemin_photo):
                print(f"⚠️  Photo introuvable : {chemin_photo}")
                continue
            
            with open(chemin_photo, "rb") as f:
                content = f.read()
            emb = extract_embedding(content)
            embeddings.append(emb)

        if embeddings:
            import json
            
            final = np.mean(embeddings, axis=0).astype(np.float32)
            bagage.embedding = final.tobytes()
            
            bagage.embeddings_list = json.dumps([e.tolist() for e in embeddings])
            db.commit()
            print(f"✅ Embedding mis à jour — {len(embeddings)} photo(s)")
        else:
            print("⚠️  Aucun embedding calculé")

    except Exception as e:
        print(f"⚠️  Embedding non calculé : {e}")

    return photos_creees


@router.get("/mes-bagages", response_model=List[BagageOut])
def mes_bagages(
    db: Session = Depends(get_db),
    passager=Depends(get_current_passager)
):
    return db.query(Bagage).filter(Bagage.id_passager == passager.id).all()


@router.get("/{bagage_id}/photos", response_model=List[PhotoBagageOut])
def get_photos_bagage(
    bagage_id: int,
    db: Session = Depends(get_db),
    passager=Depends(get_current_passager)
):
    bagage = db.query(Bagage).filter(
        Bagage.id == bagage_id,
        Bagage.id_passager == passager.id
    ).first()
    if not bagage:
        raise HTTPException(status_code=404, detail="Bagage introuvable")

    return db.query(PhotoBagage).filter(PhotoBagage.id_bagage == bagage_id).all()


@router.delete("/{bagage_id}/photos/{photo_id}")
def supprimer_photo(
    bagage_id: int,
    photo_id: int,
    db: Session = Depends(get_db),
    passager=Depends(get_current_passager)
):
    photo = db.query(PhotoBagage).filter(
        PhotoBagage.id == photo_id,
        PhotoBagage.id_bagage == bagage_id
    ).first()
    if not photo:
        raise HTTPException(status_code=404, detail="Photo introuvable")

    chemin = os.path.join(UPLOAD_DIR, f"bagage_{bagage_id}", photo.nom_fichier)
    if os.path.exists(chemin):
        os.remove(chemin)

    db.delete(photo)
    db.commit()
    return {"message": "Photo supprimée"}


@router.post("/{bagage_id}/calculer-embedding") 
async def calculer_embedding_bagage(
    bagage_id: int,
    db: Session = Depends(get_db),
    passager=Depends(get_current_passager)
):
    bagage = db.query(Bagage).filter(
        Bagage.id == bagage_id,
        Bagage.id_passager == passager.id
    ).first()
    if not bagage:
        raise HTTPException(status_code=404, detail="Bagage introuvable")

    photos = db.query(PhotoBagage).filter(
        PhotoBagage.id_bagage == bagage_id   
    ).all()
    if not photos:
        raise HTTPException(status_code=400, detail="Aucune photo pour ce bagage")

    embeddings = []
    for photo in photos:
        
        chemin = os.path.join(UPLOAD_DIR, f"bagage_{bagage_id}", photo.nom_fichier)
        if not os.path.exists(chemin):
            print(f"⚠️  Photo introuvable sur disque : {chemin}")
            continue
        with open(chemin, "rb") as f:
            content = f.read()
        emb = extract_embedding(content)
        embeddings.append(emb)

    if not embeddings:
        raise HTTPException(status_code=400, detail="Aucune photo lisible sur disque")

    final_embedding = np.mean(embeddings, axis=0).astype(np.float32)
    bagage.embedding = final_embedding.tobytes()
    db.commit()

    return {"message": f"Embedding calculé depuis {len(embeddings)} photo(s)"}
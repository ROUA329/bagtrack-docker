import cv2
from pyzbar import pyzbar
import requests
import time
import os
import numpy as np
import threading
import queue
from ultralytics import YOLO
from collections import deque
scores_buffer = {} 

INTERVALLE_SECONDES = 5
deja_detectes = {}
frame_queue = queue.Queue(maxsize=2)


OBJETS_BAGAGES = {
    "suitcase": "valise",
    "backpack": "sac à dos", 
    "handbag": "sac à main",
    "tie": "cravate",
    "umbrella": "parapluie",
    "bottle": "bouteille",
    "hat": "chapeau",
    "scarf": "écharpe",
}

def choisir_serveur():
    print("\nAdresse du serveur :")
    print("  1 — localhost:8000 (ce PC)")
    print("  2 — Adresse personnalisée")
    choix = input("Choix (1/2) : ").strip()
    if choix == "2":
        return input("Adresse : ").strip()
    return "http://localhost:8000"

def choisir_dispositif():
    print("\n🎥 BagTrack — Simulateur caméra")
    print("================================")
    print("  1 — Entrée tapis 1")
    print("  2 — Milieu tapis 1")
    print("  3 — Sortie tapis 1")
    while True:
        choix = input("Dispositif (1/2/3) : ").strip()
        if choix in ["1", "2", "3"]:
            return int(choix)



def thread_capture(cap, stop_event):
    while not stop_event.is_set():
        ret, frame = cap.read()
       
        if not ret:
            break
        
        if not frame_queue.empty():
            try:
                frame_queue.get_nowait()
            except:
                pass
        frame_queue.put(frame)



def analyser_couleur(img):
    """Analyse couleur sur la zone centrale de l'image (ignore le fond)"""
    h, w = img.shape[:2]
    
    margin_h = int(h * 0.2)
    margin_w = int(w * 0.2)
    centre = img[margin_h:h-margin_h, margin_w:w-margin_w]
    
    hsv = cv2.cvtColor(centre, cv2.COLOR_BGR2HSV)
    gris = cv2.cvtColor(centre, cv2.COLOR_BGR2GRAY)
    
    luminosite = np.mean(gris)
    saturation = np.mean(hsv[:, :, 1])

    if luminosite < 50:
        return "noir"
    if luminosite > 200 and saturation < 35:
        return "blanc"
    if saturation < 60:
        return "gris"

    couleurs = {
        "rouge":  ([0,   120, 70],  [10,  255, 255]),
        "rouge2": ([170, 120, 70],  [180, 255, 255]),
        "bleu":   ([100, 120, 70],  [130, 255, 255]),
        "vert":   ([40,  120, 70],  [80,  255, 255]),
        "jaune":  ([20,  120, 70],  [35,  255, 255]),
        "orange": ([10,  120, 70],  [20,  255, 255]),
        "violet": ([130, 120, 70],  [160, 255, 255]),
        "marron": ([10,  60,  20],  [20,  200, 150]),
    }
    
    meilleure = ("inconnu", 0)
    total_pixels = centre.shape[0] * centre.shape[1]
    
    for nom, (bas, haut) in couleurs.items():
        masque = cv2.inRange(hsv,
            np.array(bas, dtype=np.uint8),
            np.array(haut, dtype=np.uint8))
        score = cv2.countNonZero(masque)
        
        if score > meilleure[1] and score > total_pixels * 0.05:
            nom_final = "rouge" if nom == "rouge2" else nom
            meilleure = (nom_final, score)
    
    return meilleure[0]



def signaler_code_barre(server_url, id_dispositif, code_barre, frame):
    chemin = f"capture_{int(time.time())}.jpg"
    cv2.imwrite(chemin, frame)
    try:
        with open(chemin, "rb") as f:
            r = requests.post(
                f"{server_url}/detections/signaler-avec-yolo",
                data={
                    "code_barre": code_barre,
                    "id_dispositif": str(id_dispositif),
                    "confiance": "0.99",
                    "type": "code_barre_yolo"
                },
                files={"photo": ("detection.jpg", f, "image/jpeg")},
                timeout=15
            )
        if r.status_code == 200:
            print(f"✅ Bagage détecté par code barre : {code_barre}")
            return True
        elif r.status_code == 404:
            print(f"⚠️  Bagage non enregistré : {code_barre}")
            return False
        else:
            print(f"❌ Erreur {r.status_code}")
            return False
    except Exception as e:
        print(f"❌ Connexion échouée : {e}")
        return False
    finally:
        if os.path.exists(chemin):
            os.remove(chemin)

def signaler_visuel(server_url, id_dispositif, frame):
    chemin = f"capture_{int(time.time())}.jpg"
    cv2.imwrite(chemin, frame)
    try:
        with open(chemin, "rb") as f:
            r = requests.post(
                f"{server_url}/detections/signaler-visuel",
                data={
                    "id_dispositif": str(id_dispositif),
                    "confiance": "0.75",
                    "type": "visuel"
                },
                files={"photo": ("detection.jpg", f, "image/jpeg")},
                timeout=15
            )
        if r.status_code == 200:
            data = r.json()
            print(f"✅ Bagage détecté visuellement : {data.get('code_barre')}")
           
            scores_buffer[id_dispositif] = deque(maxlen=5)
            return True
        elif r.status_code == 404:
            
            if id_dispositif not in scores_buffer:
                scores_buffer[id_dispositif] = deque(maxlen=5)
            scores_buffer[id_dispositif].append(0.3)
            print(f"⚠️ Score bas — buffer: {list(scores_buffer[id_dispositif])}")
        return False
    except Exception as e:
        print(f"❌ {e}")
        return False
    finally:
        if os.path.exists(chemin):
            os.remove(chemin)



def mode_auto(server_url, id_dispositif, emplacement):
    print(f"\n🚀 BagTrack AUTO — {emplacement}")
    print("   Code barre → détection instantanée")
    print("   YOLO → uniquement si bagage détecté")
    print("   Q = quitter\n")

    print("⏳ Chargement YOLO...")
    model = YOLO("yolov8n.pt")
    print("✅ YOLO prêt !\n")

    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_FPS, 30)

    if not cap.isOpened():
        print("❌ Webcam introuvable")
        return

    stop_event = threading.Event()
    t = threading.Thread(target=thread_capture, args=(cap, stop_event), daemon=True)
    t.start()

    derniere_detection_visuelle = 0
    compteur_frames = 0
    
    
    last_valid_box = None  

    try:
        while True:
            try:
                frame = frame_queue.get(timeout=1)
            except queue.Empty:
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
                continue

            compteur_frames += 1
            affichage = frame.copy()

            
            codes = pyzbar.decode(frame)
            code_detecte = False

            for code in codes:
                code_barre = code.data.decode("utf-8")
                x, y, w, h = code.rect
                cv2.rectangle(affichage, (x, y), (x+w, y+h), (0, 255, 0), 3)
                cv2.putText(affichage, f"✓ {code_barre}",
                    (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                code_detecte = True

                maintenant = time.time()
                if code_barre not in deja_detectes or \
                   maintenant - deja_detectes[code_barre] > INTERVALLE_SECONDES:
                    deja_detectes[code_barre] = maintenant
                    print(f"\n📦 Code barre détecté : {code_barre}")
                    threading.Thread(
                        target=signaler_code_barre,
                        args=(server_url, id_dispositif, code_barre, frame.copy()),
                        daemon=True
                    ).start()

            objets_detectes = []
            bagage_present = False  
            x1, y1, x2, y2 = 0, 0, frame.shape[1], frame.shape[0]

            if compteur_frames % 5 == 0:
                results = model.track(
                    frame,
                    persist=True,
                    verbose=False,
                    conf=0.5
                )[0]

                for box in results.boxes:
                    cls_id = int(box.cls[0])
                    nom = model.names[cls_id]
                    conf = float(box.conf[0])

                    
                    if nom in OBJETS_BAGAGES and conf > 0.5:
                        x1, y1, x2, y2 = map(int, box.xyxy[0])
                        largeur = x2 - x1
                        hauteur = y2 - y1
                        
                        
                        if largeur < 80 or hauteur < 80:
                            continue

                        traduit = OBJETS_BAGAGES[nom]
                        track_id = ""
                        if results.boxes.id is not None:
                            track_id = f" ID:{int(box.id[0])}"

                        cv2.rectangle(affichage, (x1, y1), (x2, y2), (255, 100, 0), 2)
                        cv2.putText(affichage,
                            f"{traduit}{track_id} {conf:.0%}",
                            (x1, y1-8),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 100, 0), 2)

                        if traduit not in objets_detectes:
                            objets_detectes.append(traduit)

                        bagage_present = True 
                        last_valid_box = (x1, y1, x2, y2)

            
            couleur = "—"
            if bagage_present and last_valid_box:
                bx1, by1, bx2, by2 = last_valid_box
                roi = frame[by1:by2, bx1:bx2]
                if roi.size > 0:
                    couleur = analyser_couleur(roi)
                    if couleur == "inconnu":
                        couleur = "noir"  

           
            if not code_detecte and bagage_present:
                maintenant = time.time()
                if maintenant - derniere_detection_visuelle > INTERVALLE_SECONDES:
                   
                    if id_dispositif not in scores_buffer:
                        scores_buffer[id_dispositif] = deque(maxlen=5)
                    scores_buffer[id_dispositif].append(1.0)
                    
                    nb_votes = len(scores_buffer[id_dispositif])
                    score_moyen = sum(scores_buffer[id_dispositif]) / nb_votes
                    print(f"👁 Vote temporel : {nb_votes}/5 détections, score moyen={score_moyen:.2f}")
                    
                   
                    if nb_votes >= 3 and score_moyen >= 0.60:
                        derniere_detection_visuelle = maintenant
                        scores_buffer[id_dispositif].clear()
                        print(f"✅ Bagage confirmé par vote : {', '.join(objets_detectes)} ({couleur})")
                        threading.Thread(
                            target=signaler_visuel,
                            args=(server_url, id_dispositif, frame.copy()),
                            daemon=True
                        ).start()
                    else:
                        derniere_detection_visuelle = maintenant

           
            overlay = affichage.copy()
            cv2.rectangle(overlay, (0, 0), (420, 95), (0, 0, 0), -1)
            cv2.addWeighted(overlay, 0.4, affichage, 0.6, 0, affichage)

            cv2.putText(affichage, f"Couleur: {couleur}",
                (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 255), 2)

            if objets_detectes:
                cv2.putText(affichage,
                    f"Objets: {', '.join(objets_detectes)}",
                    (10, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)

            if bagage_present:
                statut = "✓ CODE BARRE" if code_detecte else "📦 BAGAGE YOLO"
                couleur_statut = (0, 255, 0) if code_detecte else (0, 165, 255)
            else:
                statut = "👁 EN ATTENTE..."
                couleur_statut = (150, 150, 150)

            cv2.putText(affichage, statut,
                (10, affichage.shape[0]-10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, couleur_statut, 2)

            cv2.putText(affichage, f"BagTrack | {emplacement} | Q=quitter",
                (affichage.shape[1]-350, affichage.shape[0]-10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)

            cv2.imshow(f"BagTrack AUTO — {emplacement}", affichage)

            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    finally:
        stop_event.set()
        cap.release()
        cv2.destroyAllWindows()
        print("\n🛑 Simulateur arrêté.")


if __name__ == "__main__":
    server_url = choisir_serveur()
    id_dispositif = choisir_dispositif()
    emplacements = {1: "Entrée tapis 1", 2: "Milieu tapis 1", 3: "Sortie tapis 1"}
    emplacement = emplacements[id_dispositif]
    mode_auto(server_url, id_dispositif, emplacement)
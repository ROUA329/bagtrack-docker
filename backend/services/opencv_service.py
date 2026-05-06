import cv2
import numpy as np
from PIL import Image
from sklearn.metrics.pairwise import cosine_similarity
import io
import asyncio
import queue
import threading

_ocr_reader = None

def get_ocr_reader():
    global _ocr_reader
    if _ocr_reader is None:
        import easyocr
        _ocr_reader = easyocr.Reader(['en', 'fr'], gpu=False, verbose=False)
    return _ocr_reader


SIMILARITY_THRESHOLD = 0.65


frame_buffer = queue.Queue(maxsize=10)


def producer_thread(video_source):
    """Thread producteur : lit une vidéo/caméra et remplit le tampon."""
    cap = cv2.VideoCapture(video_source)
    if not cap.isOpened():
        print(f"[PROD] ❌ Impossible d'ouvrir : {video_source}")
        return
    print(f"[PROD] Démarrage — source: {video_source}")
    while True:
        ret, frame = cap.read()
        if not ret:
            print("[PROD] Fin de la source vidéo")
            break
        try:
            frame_buffer.put_nowait(frame)
        except queue.Full:
            pass  
    cap.release()


def consumer_loop():
    """
    Boucle consommateur : récupère les frames du tampon et appelle
    analyser_bagage_frame(). Tourne indéfiniment jusqu'à interruption.
    N'est PAS utilisé dans simulate.py — simulate.py gère son propre
    cycle producteur/consommateur avec la webcam directement.
    """
    print("[CONS] Démarrage boucle consommateur")
    while True:
        try:
            frame = frame_buffer.get(timeout=5)
            
            resultat = _analyser_frame_locale(frame)
            if resultat:
                print(f"[CONS] Détection : {resultat}")
        except queue.Empty:
            print("[CONS] Tampon vide depuis 5s — attente...")
        except KeyboardInterrupt:
            print("[CONS] Arrêt")
            break


def _analyser_frame_locale(frame) -> dict | None:
    """
    Analyse une frame OpenCV brute (numpy array).
    Retourne un dict de résultats ou None si rien détecté.
    Utilisé par consumer_loop() uniquement.
    """
    try:
        couleur = _couleur_dominante_frame(frame)
        return {"couleur": couleur} if couleur != "inconnu" else None
    except Exception as e:
        print(f"[CONS] Erreur analyse frame : {e}")
        return None


def _couleur_dominante_frame(frame) -> str:
    """Analyse rapide de la couleur dominante d'une frame OpenCV."""
    img_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    pixels = img_rgb.reshape(-1, 3).astype(np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 10, 1.0)
    _, labels, centers = cv2.kmeans(
        pixels, 3, None, criteria, 10, cv2.KMEANS_RANDOM_CENTERS
    )
    counts = np.bincount(labels.flatten())
    dominant = centers[np.argmax(counts)].astype(int)
    return rgb_vers_nom(int(dominant[0]), int(dominant[1]), int(dominant[2]))



def analyser_bagage(chemin_image: str) -> dict:
    try:
        img = cv2.imread(chemin_image)
        if img is None:
            return {"couleur": None, "forme": None}

        h, w = img.shape[:2]
       
        margin_h = int(h * 0.15)
        margin_w = int(w * 0.15)
        centre = img[margin_h:h-margin_h, margin_w:w-margin_w]

        hsv = cv2.cvtColor(centre, cv2.COLOR_BGR2HSV)
        gris_centre = cv2.cvtColor(centre, cv2.COLOR_BGR2GRAY)

        luminosite = np.mean(gris_centre)
        saturation = np.mean(hsv[:, :, 1])

      
        if luminosite < 60:
            couleur = "noir"
        elif luminosite > 190 and saturation < 40:
            couleur = "blanc"
        elif saturation < 55:
            couleur = "gris"
        else:
            
            h_channel = hsv[:, :, 0]
            total = h_channel.size
            scores = {}
            plages = {
                "rouge":  [(0, 10), (170, 180)],
                "orange": [(10, 22)],
                "jaune":  [(22, 38)],
                "vert":   [(38, 85)],
                "bleu":   [(85, 125)],
                "violet": [(125, 150)],
                "rose":   [(150, 170)],
            }
            for nom, ranges in plages.items():
                score = 0
                for (bas, haut) in ranges:
                    masque = cv2.inRange(hsv,
                        np.array([bas, 50, 50], dtype=np.uint8),
                        np.array([haut, 255, 255], dtype=np.uint8))
                    score += cv2.countNonZero(masque)
                scores[nom] = score / total

            couleur = max(scores, key=scores.get)
            if scores[couleur] < 0.05:
                couleur = "gris"

        
        gris = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        _, thresh = cv2.threshold(gris, 127, 255, cv2.THRESH_BINARY)
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        forme = "rectangulaire"
        if contours:
            contour = max(contours, key=cv2.contourArea)
            x, y, w, h = cv2.boundingRect(contour)
            ratio = w / h if h != 0 else 1
            if ratio > 1.3:
                forme = "horizontale"
            elif ratio < 0.7:
                forme = "verticale"

        return {"couleur": couleur, "forme": forme}

    except Exception as e:
        print(f"Erreur OpenCV : {e}")
        return {"couleur": None, "forme": None}


def rgb_vers_nom(r: int, g: int, b: int) -> str:
    
    img_pixel = np.uint8([[[b, g, r]]]) 
    hsv_pixel = cv2.cvtColor(img_pixel, cv2.COLOR_BGR2HSV)[0][0]
    h, s, v = int(hsv_pixel[0]), int(hsv_pixel[1]), int(hsv_pixel[2])

  
    if v < 60:
        return "noir"

    
    if v > 180 and s < 40:
        return "blanc"

    
    if s < 50:
        return "gris"

   
    if s >= 50:
        if h < 10 or h >= 170:
            return "rouge"
        if 10 <= h < 22:
            return "orange"
        if 22 <= h < 38:
            return "jaune"
        if 38 <= h < 85:
            return "vert"
        if 85 <= h < 125:
            return "bleu"
        if 125 <= h < 150:
            return "violet"
        if 150 <= h < 170:
            return "rose"

    return "inconnu"

def extract_embedding(image_bytes: bytes) -> np.ndarray:
    try:
        import torch
        import clip
        from PIL import Image
        import io

        global _clip_model, _clip_preprocess
        if '_clip_model' not in globals() or _clip_model is None:
            device = "cpu"
            _clip_model, _clip_preprocess = clip.load("ViT-B/32", device=device)
            print("[CLIP] ✅ Modèle chargé !")

        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        img_tensor = _clip_preprocess(img).unsqueeze(0)

        with torch.no_grad():
            features = _clip_model.encode_image(img_tensor)
            features = features / features.norm(dim=-1, keepdim=True)

        emb = features.squeeze().numpy().astype(np.float32)
        return emb

    except Exception as e:
        print(f"[CLIP] Erreur : {e} → fallback MobileNetV2")
        # Fallback vers l'ancien code MobileNetV2
        import tensorflow as tf
        from tensorflow.keras.applications import MobileNetV2
        from tensorflow.keras.applications.mobilenet_v2 import preprocess_input
        global _mobilenet_model
        if '_mobilenet_model' not in globals() or _mobilenet_model is None:
            _mobilenet_model = MobileNetV2(weights='imagenet', include_top=False, pooling='avg', input_shape=(224, 224, 3))
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        img = img.resize((224, 224))
        img_array = np.expand_dims(np.array(img, dtype=np.float32), axis=0)
        features = _mobilenet_model.predict(preprocess_input(img_array), verbose=0)[0]
        norm = np.linalg.norm(features)
        return (features / (norm + 1e-8)).astype(np.float32)
        
    
def extract_embeddings_multi(images_bytes: list[bytes]) -> list[np.ndarray]:
    """
    Retourne un embedding par image — pas de moyenne.
    Permet de couvrir tous les angles au check-in.
    """
    embeddings = []
    for img_bytes in images_bytes:
        emb = extract_embedding(img_bytes)  
        embeddings.append(emb)
    return embeddings


def score_combine(
    emb_detection: np.ndarray,
    embeddings_ref: list[np.ndarray],
    texte_ref: str,
    texte_detecte: str,
    couleur_ref: str,
    couleur_detectee: str
) -> float:
    """
    Score final pondéré sur 3 critères :
    - 60% embedding (max sur tous les angles du check-in)
    - 25% OCR brand match
    - 15% couleur
    """
    # Embedding : max sur tous les angles
    scores_emb = [
        cosine_similarity([ref], [emb_detection])[0][0]
        for ref in embeddings_ref
    ]
    score_emb = max(scores_emb) if scores_emb else 0.0

    
    from rapidfuzz import fuzz
    def _ocr_similarity(ref: str, det: str) -> float:
        if not ref or not det:
            return 0.0
        mots_ref = [m for m in ref.lower().split() if len(m) > 2]
        mots_det = [m for m in det.lower().split() if len(m) > 2]
        if not mots_ref or not mots_det:
            return 0.0
        meilleur = 0.0
        for mr in mots_ref:
            for md in mots_det:
                score = fuzz.ratio(mr, md) / 100.0
                if score > meilleur:
                    meilleur = score
        return meilleur
    score_ocr = _ocr_similarity(texte_ref, texte_detecte)

    
    score_couleur = 1.0 if (
        couleur_ref and couleur_detectee and
        couleur_ref.lower() == couleur_detectee.lower()
    ) else 0.0

    final = (0.85 * score_emb) + (0.10 * score_ocr) + (0.05 * score_couleur)

    print(f"[SCORE] emb={score_emb:.3f} ocr={score_ocr:.1f} couleur={score_couleur:.1f} → final={final:.3f}")
    return final

def compute_similarity(emb1: np.ndarray, emb2: np.ndarray) -> float:
    return cosine_similarity([emb1], [emb2])[0][0]


def is_same_baggage(reference_embedding: np.ndarray,
                    detected_crop_bytes: bytes) -> bool:
    detected_emb = extract_embedding(detected_crop_bytes)
    score = compute_similarity(reference_embedding, detected_emb)
    print(f"[BagTrack] Similarity score: {score:.3f}")
    return score >= SIMILARITY_THRESHOLD


def extraire_texte_ocr(image_bytes: bytes) -> str:
    """Extrait le texte visible sur le bagage (logos, étiquettes, marques)"""
    try:
        import easyocr
        import numpy as np
        
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        img_np = np.array(img)
        
        reader = get_ocr_reader()
        resultats = reader.readtext(img_np, detail=0)
        
        texte = ' '.join(resultats).lower().strip()
        print(f"[OCR] Texte détecté : '{texte}'")
        return texte
    except Exception as e:
        print(f"[OCR] Erreur : {e}")
        return ""
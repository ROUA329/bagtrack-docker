from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from database import engine, Base, SessionLocal
import models
from routers import auth, bagages, detections, admin
from routers.push import router as push_router
from websocket_manager import manager
from auth_utils import decode_token

app = FastAPI(title="BagTrack API")

app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

Base.metadata.create_all(bind=engine)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "http://192.168.113.119:5173",
        "https://*.ngrok-free.app",
        "https://*.ngrok.io",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(bagages.router)
app.include_router(detections.router)
app.include_router(admin.router)
app.include_router(push_router)
import asyncio
from datetime import datetime

async def supprimer_comptes_expires():
    while True:
        await asyncio.sleep(3600) 
        db = SessionLocal()
        try:
            comptes_expires = db.query(models.Compte).filter(
                models.Compte.date_expiration != None,
                models.Compte.date_expiration <= datetime.utcnow()
            ).all()

            for compte in comptes_expires:
                passager = db.query(models.Passager).filter(
                    models.Passager.id_compte == compte.id
                ).first()
                if passager:
                    
                    for bagage in passager.bagages:
                        for detection in bagage.detections:
                            db.delete(detection)
                        for anomalie in bagage.anomalies:
                            db.delete(anomalie)
                        db.delete(bagage)
                    for notif in passager.notifications:
                        db.delete(notif)
                    db.delete(passager)
                db.delete(compte)
                print(f"[Suppression] Compte {compte.email} supprimé ✅")

            if comptes_expires:
                db.commit()
        except Exception as e:
            print(f"[Suppression] Erreur : {e}")
        finally:
 
           db.close()



@app.on_event("startup")
async def precharger_ocr():
    try:
        import easyocr
        print("[OCR] Pré-chargement du modèle EasyOCR...")
        reader = easyocr.Reader(['en', 'fr'], gpu=False, verbose=False)
        print("[OCR] ✅ Modèle EasyOCR prêt !")
    except Exception as e:
        print(f"[OCR] ⚠️ Erreur pré-chargement : {e}")

@app.on_event("startup")
async def startup_event():
    db = SessionLocal()
    try:
        if not db.query(models.Aeroport).first():
            db.add(models.Aeroport(nom="Aeroport Tunis-Carthage", ville="Tunis", pays="Tunisie"))
            db.commit()
        if not db.query(models.Tapis).first():
            db.add(models.Tapis(numero=1, statut="actif", id_aeroport=1))
            db.commit()
        if not db.query(models.Vol).first():
            db.add(models.Vol(numero_vol="TU101", aeroport_depart="Tunis-Carthage", aeroport_arrivee="Paris-CDG"))
            db.add(models.Vol(numero_vol="TU202", aeroport_depart="Tunis-Carthage", aeroport_arrivee="Londres-LHR"))
            db.add(models.Vol(numero_vol="TU303", aeroport_depart="Tunis-Carthage", aeroport_arrivee="Dubai-DXB"))
            db.commit()
        if not db.query(models.DispositifDetection).first():
            db.add(models.DispositifDetection(emplacement="Entree tapis 1", position_x=1.0, position_y=0.0, type="camera", id_tapis=1))
            db.add(models.DispositifDetection(emplacement="Milieu tapis 1", position_x=2.0, position_y=0.0, type="camera", id_tapis=1))
            db.add(models.DispositifDetection(emplacement="Sortie tapis 1", position_x=3.0, position_y=0.0, type="camera", id_tapis=1))
            db.commit()
    finally:
        db.close()
@app.on_event("startup")
async def lancer_tache_suppression():
    asyncio.create_task(supprimer_comptes_expires())

@app.websocket("/ws/{token}")
async def websocket_endpoint(websocket: WebSocket, token: str):
    # On déplace la validation dans le manager
    passager_id = await manager.connecter(websocket, token)
    if not passager_id:
        return
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.deconnecter(passager_id)

@app.get("/")
def root():
    return {"message": "BagTrack API opérationnelle"}
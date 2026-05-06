# backend/routers/push.py
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel
from database import get_db
from dependencies import get_current_passager
from models import Passager
import json, os

router = APIRouter(prefix="/push", tags=["Push"])

class SubscriptionSchema(BaseModel):
    subscription: dict   

@router.get("/vapid-public-key")
def get_vapid_key():
    """Le frontend récupère cette clé pour créer l'abonnement."""
    return {"publicKey": os.getenv("VAPID_PUBLIC_KEY", "")}

@router.post("/subscribe")
def subscribe(
    data: SubscriptionSchema,
    db: Session = Depends(get_db),
    passager = Depends(get_current_passager)
):
    """Sauvegarde l'abonnement Web Push du passager en base."""
    passager.push_subscription = json.dumps(data.subscription)
    db.commit()
    return {"message": "Abonnement Web Push enregistré"}

@router.delete("/unsubscribe")
def unsubscribe(
    db: Session = Depends(get_db),
    passager = Depends(get_current_passager)
):
    passager.push_subscription = None
    db.commit()
    return {"message": "Désabonné"}
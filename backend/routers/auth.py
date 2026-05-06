from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from database import get_db
from models import Compte, Passager
from schemas import CompteCreate, CompteLogin, Token
from dependencies import get_current_passager, get_current_compte
from auth_utils import (
    hash_password, verify_password,
    create_access_token, create_refresh_token,
    create_ws_token, decode_refresh_token
)
from pydantic import BaseModel


router = APIRouter(prefix="/auth", tags=["Authentification"])


class RefreshRequest(BaseModel):
    refresh_token: str


class ProfilUpdate(BaseModel):
    notif_email: bool = False
    notif_whatsapp: bool = False
    notif_push: bool = False


@router.post("/inscription", response_model=Token)
def inscription(data: CompteCreate, db: Session = Depends(get_db)):
    existe = db.query(Compte).filter(Compte.email == data.email).first()
    if existe:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Un compte avec cet email existe déjà"
        )

    compte = Compte(
        email=data.email,
        mot_de_passe=hash_password(data.mot_de_passe)
    )
    db.add(compte)
    db.flush()

    passager = Passager(
        nom=data.nom,
        prenom=data.prenom,
        email=data.email,
        telephone=data.telephone,
        id_compte=compte.id,
        whatsapp_optin=False,
        notif_email=False,
        notif_whatsapp=False,
        notif_push=False,
    )
    db.add(passager)
    db.commit()
    db.refresh(passager)

    access_token = create_access_token({"sub": str(compte.id), "email": compte.email})
    refresh_token = create_refresh_token({"sub": str(compte.id)})
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "role": compte.role 
    }


@router.post("/connexion", response_model=Token)
def connexion(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    compte = db.query(Compte).filter(Compte.email == form_data.username).first()
    if not compte or not verify_password(form_data.password, compte.mot_de_passe):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou mot de passe incorrect"
        )

    access_token = create_access_token({"sub": str(compte.id), "email": compte.email})
    refresh_token = create_refresh_token({"sub": str(compte.id)})
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "role": compte.role
    }


@router.post("/refresh")
def refresh_access_token(data: RefreshRequest, db: Session = Depends(get_db)):
    payload = decode_refresh_token(data.refresh_token)
    if not payload:
        raise HTTPException(status_code=401, detail="Refresh token invalide ou expiré")

    compte_id = int(payload.get("sub"))
    compte = db.query(Compte).filter(Compte.id == compte_id).first()
    if not compte:
        raise HTTPException(status_code=401, detail="Compte introuvable")

    new_access = create_access_token({"sub": str(compte_id)})
    return {"access_token": new_access, "token_type": "bearer"}


@router.get("/ws-token")
def get_ws_token(passager=Depends(get_current_passager)):
    token = create_ws_token({"sub": str(passager.id_compte), "passager_id": passager.id})
    return {"ws_token": token}


@router.get("/profil")
def get_profil(
    db: Session = Depends(get_db),
    compte=Depends(get_current_compte)
):
    if compte.role == 'admin':
        return {
            "nom": "Admin",
            "prenom": "BagTrack",
            "email": compte.email,
            "telephone": None,
            "notif_email": False,
            "notif_whatsapp": False,
            "notif_push": False,
            "role": "admin",
        }
    passager = db.query(Passager).filter(Passager.id_compte == compte.id).first()
    if not passager:
        raise HTTPException(status_code=404, detail="Passager introuvable")
    return {
        "nom": passager.nom,
        "prenom": passager.prenom,
        "email": passager.email,
        "telephone": passager.telephone,
        "notif_email": getattr(passager, 'notif_email', False),
        "notif_whatsapp": getattr(passager, 'notif_whatsapp', False),
        "notif_push": getattr(passager, 'notif_push', False),
        "role": "passager",
    }


@router.patch("/profil")
def update_profil(
    data: ProfilUpdate,
    passager=Depends(get_current_passager),
    db: Session = Depends(get_db)
):
    p = db.query(Passager).filter(Passager.id == passager.id).first()
    p.notif_email = data.notif_email
    p.notif_whatsapp = data.notif_whatsapp
    p.notif_push = data.notif_push
    p.whatsapp_optin = data.notif_whatsapp
    db.commit()
    return {"message": "Préférences mises à jour"}
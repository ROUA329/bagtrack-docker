from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from database import get_db
from models import Compte, Passager
from auth_utils import decode_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/connexion")

def get_current_passager(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> Passager:
    payload = decode_token(token)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalide ou expiré"
        )
    
    compte_id = int(payload.get("sub"))
    compte = db.query(Compte).filter(Compte.id == compte_id).first()
    if not compte:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Compte introuvable"
        )
    
    passager = db.query(Passager).filter(
        Passager.id_compte == compte.id
    ).first()
    if not passager:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Passager introuvable"
        )
    
    return passager
def get_current_admin(
    passager: Passager = Depends(get_current_passager),
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):
    compte = db.query(Compte).filter(Compte.id == passager.id_compte).first()
    if not compte or compte.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accès réservé aux administrateurs"
        )
    return passager



def get_current_compte(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> Compte:
    payload = decode_token(token)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalide ou expiré"
        )
    compte_id = int(payload.get("sub"))
    compte = db.query(Compte).filter(Compte.id == compte_id).first()
    if not compte:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Compte introuvable"
        )
    return compte
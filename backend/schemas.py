from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime
from typing import List

class CompteCreate(BaseModel):
    email: str
    mot_de_passe: str
    nom: str
    prenom: str
    telephone: Optional[str] = None

class CompteLogin(BaseModel):
    email: str
    mot_de_passe: str

class Token(BaseModel):
    access_token: str
    token_type: str

class PassagerOut(BaseModel):
    id: int
    nom: str
    prenom: str
    email: str

    class Config:
        from_attributes = True
class BagageCreate(BaseModel):
    code_barre: str
    id_vol: int
    couleur: Optional[str] = None
    forme: Optional[str] = None


class VolCreate(BaseModel):
    numero_vol: str
    aeroport_depart: str
    aeroport_arrivee: str

class VolOut(BaseModel):
    id: int
    numero_vol: str
    aeroport_depart: str
    aeroport_arrivee: str

    class Config:
        from_attributes = True
class DetectionCreate(BaseModel):
    code_barre: str
    id_dispositif: int
    confiance: Optional[float] = None
    image_capturee: Optional[str] = None
    type: str = "code_barre"

class DetectionOut(BaseModel):
    id: int
    date_heure: datetime
    confiance: Optional[float]
    image_capturee: Optional[str]
    type: str
    id_bagage: int
    id_dispositif: int

    class Config:
        from_attributes = True

class NotificationOut(BaseModel):
    id: int
    message: str
    date_envoi: datetime
    type: str
    statut_envoi: str
    id_passager: int
    id_detection: Optional[int] = None

    class Config:
        from_attributes = True
class PhotoBagageOut(BaseModel):
    id: int
    id_bagage: int
    nom_fichier: str
    url: str
    angle: Optional[str] = None
    date_ajout: datetime

    class Config:
        from_attributes = True

class BagageOut(BaseModel):
    id: int
    code_barre: str
    statut: str
    couleur: Optional[str] = None
    forme: Optional[str] = None
    id_passager: int
    id_vol: int
    photos_liste: List[PhotoBagageOut] = []

    class Config:
        from_attributes = True
class Token(BaseModel):
    access_token: str
    refresh_token: str | None = None  
    token_type: str
    role: Optional[str] = None 
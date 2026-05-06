
from sqlalchemy.orm import relationship
from datetime import datetime
from database import Base
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text, LargeBinary, Boolean
class Aeroport(Base):
    __tablename__ = "aeroports"
    id = Column(Integer, primary_key=True, index=True)
    nom = Column(String, nullable=False)
    ville = Column(String, nullable=False)
    pays = Column(String, nullable=False)
    tapis = relationship("Tapis", back_populates="aeroport")

class Tapis(Base):
    __tablename__ = "tapis"
    id = Column(Integer, primary_key=True, index=True)
    numero = Column(Integer, nullable=False)
    statut = Column(String, default="actif")
    id_aeroport = Column(Integer, ForeignKey("aeroports.id"))
    id_vol = Column(Integer, ForeignKey("vols.id"), nullable=True)
    aeroport = relationship("Aeroport", back_populates="tapis")
    vol = relationship("Vol", back_populates="tapis")
    dispositifs = relationship("DispositifDetection", back_populates="tapis")

class Vol(Base):
    __tablename__ = "vols"
    id = Column(Integer, primary_key=True, index=True)
    numero_vol = Column(String, nullable=False)
    aeroport_depart = Column(String, nullable=False)
    aeroport_arrivee = Column(String, nullable=False)
    tapis = relationship("Tapis", back_populates="vol")
    bagages = relationship("Bagage", back_populates="vol")

class Compte(Base):
    __tablename__ = "comptes"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, nullable=False)
    mot_de_passe = Column(String, nullable=False)
    statut = Column(String, default="actif")
    role = Column(String, default="passager")
    date_creation = Column(DateTime, default=datetime.utcnow)
    date_expiration = Column(DateTime, nullable=True)
    passager = relationship("Passager", back_populates="compte", uselist=False)

class Passager(Base):
    __tablename__ = "passagers"
    id = Column(Integer, primary_key=True, index=True)
    nom = Column(String, nullable=False)
    prenom = Column(String, nullable=False)
    email = Column(String, nullable=False)
    telephone = Column(String, nullable=True)
    whatsapp_optin = Column(Boolean, default=False)
    numero_vol = Column(String, nullable=True)
    id_compte = Column(Integer, ForeignKey("comptes.id"))
    compte = relationship("Compte", back_populates="passager")
    bagages = relationship("Bagage", back_populates="passager")
    notifications = relationship("Notification", back_populates="passager")
    push_subscription = Column(Text, nullable=True)
    notif_email    = Column(Boolean, default=True)   
    notif_whatsapp = Column(Boolean, default=True)   
    notif_push     = Column(Boolean, default=True)   

class Bagage(Base):
    __tablename__ = "bagages"
    id = Column(Integer, primary_key=True, index=True)
    code_barre = Column(String, unique=True, nullable=False)
    statut = Column(String, default="enregistre")
    couleur = Column(String, nullable=True)
    forme = Column(String, nullable=True)
    id_passager = Column(Integer, ForeignKey("passagers.id"))
    id_vol = Column(Integer, ForeignKey("vols.id"))
    passager = relationship("Passager", back_populates="bagages")
    vol = relationship("Vol", back_populates="bagages")
    detections = relationship("Detection", back_populates="bagage")
    anomalies = relationship("Anomalie", back_populates="bagage")
    photos_liste = relationship("PhotoBagage", back_populates="bagage", cascade="all, delete-orphan")
    embeddings_list = Column(Text, nullable=True)
    embedding = Column(LargeBinary, nullable=True)
    texte_ocr = Column(String, nullable=True)

class DispositifDetection(Base):
    __tablename__ = "dispositifs_detection"
    id = Column(Integer, primary_key=True, index=True)
    emplacement = Column(String, nullable=False)
    position_x = Column(Float, nullable=True)
    position_y = Column(Float, nullable=True)
    type = Column(String, default="camera")
    actif = Column(Boolean, default=True)       
    distance = Column(Float, nullable=True)    
    id_tapis = Column(Integer, ForeignKey("tapis.id"))
    tapis = relationship("Tapis", back_populates="dispositifs")
    detections = relationship("Detection", back_populates="dispositif")

class Detection(Base):
    __tablename__ = "detections"
    id = Column(Integer, primary_key=True, index=True)
    date_heure = Column(DateTime, default=datetime.utcnow, index=True)
    confiance = Column(Float, nullable=True)
    image_capturee = Column(String, nullable=True)
    type = Column(String, nullable=False)
    id_bagage = Column(Integer, ForeignKey("bagages.id"), index=True)
    id_dispositif = Column(Integer, ForeignKey("dispositifs_detection.id"))
    bagage = relationship("Bagage", back_populates="detections")
    dispositif = relationship("DispositifDetection", back_populates="detections")
    notifications = relationship("Notification", back_populates="detection")

class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True, index=True)
    message = Column(String, nullable=False)
    date_envoi = Column(DateTime, default=datetime.utcnow)
    type = Column(String, nullable=False)
    statut_envoi = Column(String, default="envoye")
    id_passager = Column(Integer, ForeignKey("passagers.id"))
    id_detection = Column(Integer, ForeignKey("detections.id"), nullable=True)
    passager = relationship("Passager", back_populates="notifications")
    detection = relationship("Detection", back_populates="notifications")

class Anomalie(Base):
    __tablename__ = "anomalies"
    id = Column(Integer, primary_key=True, index=True)
    type = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    date = Column(DateTime, default=datetime.utcnow)
    statut = Column(String, default="ouvert")
    id_bagage = Column(Integer, ForeignKey("bagages.id"))
    bagage = relationship("Bagage", back_populates="anomalies")
    note_resolution = Column(Text, nullable=True)
    date_resolution = Column(DateTime, nullable=True)
    nouveau_statut_bagage = Column(String, nullable=True)
class PushSubscription(Base):
    __tablename__ = "push_subscriptions"
    id = Column(Integer, primary_key=True, index=True)
    id_passager = Column(Integer, ForeignKey("passagers.id"))
    endpoint = Column(String, nullable=False)
    p256dh = Column(String, nullable=False)
    auth = Column(String, nullable=False)
class PhotoBagage(Base):
    __tablename__ = "photos_bagages"
    id = Column(Integer, primary_key=True, index=True)
    id_bagage = Column(Integer, ForeignKey("bagages.id"), nullable=False)
    nom_fichier = Column(String, nullable=False)
    url = Column(String, nullable=False)
    angle = Column(String, nullable=True)
    date_ajout = Column(DateTime, default=datetime.utcnow)
    bagage = relationship("Bagage", back_populates="photos_liste")
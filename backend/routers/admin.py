from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from database import get_db
from models import Bagage, Anomalie, DispositifDetection, Detection, Notification, Vol, Tapis
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from datetime import timedelta
router = APIRouter(prefix="/admin", tags=["Admin"])



@router.get("/stats")
def statistiques(db: Session = Depends(get_db)):
    total = db.query(Bagage).count()
    detectes = db.query(Bagage).filter(Bagage.statut == "detecte").count()
    recuperes = db.query(Bagage).filter(Bagage.statut == "recupere").count()
    enregistres = db.query(Bagage).filter(Bagage.statut == "enregistre").count()
    anomalies_ouvertes = db.query(Anomalie).filter(Anomalie.statut == "ouvert").count()
    total_detections = db.query(Detection).count()
    taux = round((recuperes / total * 100), 1) if total > 0 else 0
    return {
        "total_bagages": total,
        "detectes": detectes,
        "recuperes": recuperes,
        "enregistres": enregistres,
        "anomalies_ouvertes": anomalies_ouvertes,
        "total_detections": total_detections,
        "taux_recuperation": taux
    }

@router.get("/bagages")
def tous_les_bagages(statut: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(Bagage)
    if statut:
        q = q.filter(Bagage.statut == statut)
    return [{"id": b.id, "code_barre": b.code_barre, "statut": b.statut,
             "couleur": b.couleur, "forme": b.forme, "id_passager": b.id_passager,
             "id_vol": b.id_vol} for b in q.all()]

class ResolutionRequest(BaseModel):
    note: str = ""
    nouveau_statut_bagage: str = "detecte"

@router.get("/anomalies")
def toutes_les_anomalies(db: Session = Depends(get_db)):
    anomalies = db.query(Anomalie).order_by(Anomalie.date.desc()).all()
    return [{
        "id": a.id,
        "type": a.type,
        "description": a.description,
        "date": a.date.isoformat(),
        "statut": a.statut,
        "id_bagage": a.id_bagage,
        "note_resolution": a.note_resolution,
        "date_resolution": a.date_resolution.isoformat() if a.date_resolution else None,
        "nouveau_statut_bagage": a.nouveau_statut_bagage,
        
        "passager_nom": a.bagage.passager.nom if a.bagage and a.bagage.passager else None,
        "passager_prenom": a.bagage.passager.prenom if a.bagage and a.bagage.passager else None,
        "code_barre": a.bagage.code_barre if a.bagage else None,
    } for a in anomalies]

@router.patch("/anomalies/{anomalie_id}/resoudre")
def resoudre_anomalie(
    anomalie_id: int,
    data: ResolutionRequest,
    db: Session = Depends(get_db)
):
    anomalie = db.query(Anomalie).filter(Anomalie.id == anomalie_id).first()
    if not anomalie:
        raise HTTPException(404, "Anomalie introuvable")

    anomalie.statut = "resolu"
    anomalie.note_resolution = data.note
    anomalie.date_resolution = datetime.utcnow()
    anomalie.nouveau_statut_bagage = data.nouveau_statut_bagage

    bagage = db.query(Bagage).filter(Bagage.id == anomalie.id_bagage).first()
    if bagage:
        bagage.statut = data.nouveau_statut_bagage

    db.commit()
    return {"message": "Anomalie résolue"}

@router.get("/dispositifs")
def tous_les_dispositifs(db: Session = Depends(get_db)):
    return [{"id": d.id, "emplacement": d.emplacement, "type": d.type,
             "id_tapis": d.id_tapis, "nb_detections": len(d.detections),
             "actif": getattr(d, 'actif', True),        # ✅
             "distance": getattr(d, 'distance', None)}  # ✅
            for d in db.query(DispositifDetection).all()]

@router.get("/performance")
def performance(db: Session = Depends(get_db)):
    dispositifs = db.query(DispositifDetection).all()
    perf_dispositifs = [{"id": d.id, "emplacement": d.emplacement,
                         "nb_detections": len(d.detections)} for d in dispositifs]
    total = db.query(Bagage).count()
    recuperes = db.query(Bagage).filter(Bagage.statut == "recupere").count()
    detectes = db.query(Bagage).filter(Bagage.statut == "detecte").count()
    taux = round((recuperes / total * 100), 1) if total > 0 else 0
    return {
        "taux_recuperation": taux,
        "total_bagages": total,
        "recuperes": recuperes,
        "detectes": detectes,
        "dispositifs": perf_dispositifs
    }



class VolSchema(BaseModel):
    numero_vol: str
    aeroport_depart: str
    aeroport_arrivee: str

@router.get("/vols")
def liste_vols(db: Session = Depends(get_db)):
    return [{"id": v.id, "numero_vol": v.numero_vol,
             "aeroport_depart": v.aeroport_depart,
             "aeroport_arrivee": v.aeroport_arrivee} for v in db.query(Vol).all()]

@router.post("/vols")
def creer_vol(data: VolSchema, db: Session = Depends(get_db)):
    v = Vol(**data.dict())
    db.add(v)
    db.commit()
    db.refresh(v)
    return v

@router.delete("/vols/{id}")
def supprimer_vol(id: int, db: Session = Depends(get_db)):
    v = db.query(Vol).filter(Vol.id == id).first()
    if not v:
        raise HTTPException(404, "Vol introuvable")
    db.delete(v)
    db.commit()
    return {"message": "Vol supprimé"}



class DispositifSchema(BaseModel):
    emplacement: str
    type: str
    id_tapis: Optional[int] = None
    distance: Optional[float] = None  # ✅ distance en mètres

class DispositifToggle(BaseModel):
    actif: bool

@router.post("/dispositifs")
def creer_dispositif(data: DispositifSchema, db: Session = Depends(get_db)):
    d = DispositifDetection(**data.dict())
    db.add(d)
    db.commit()
    db.refresh(d)
    return d

@router.delete("/dispositifs/{id}")
def supprimer_dispositif(id: int, db: Session = Depends(get_db)):
    d = db.query(DispositifDetection).filter(DispositifDetection.id == id).first()
    if not d:
        raise HTTPException(404, "Dispositif introuvable")
    db.delete(d)
    db.commit()
    return {"message": "Dispositif supprimé"}
@router.patch("/dispositifs/{id}/toggle")
def toggle_dispositif(id: int, data: DispositifToggle, db: Session = Depends(get_db)):
    d = db.query(DispositifDetection).filter(DispositifDetection.id == id).first()
    if not d:
        raise HTTPException(404, "Dispositif introuvable")
    d.actif = data.actif
    db.commit()
    return {"message": f"Dispositif {'activé' if data.actif else 'désactivé'}"}
class TapisAssignSchema(BaseModel):
    id_vol: Optional[int] = None

@router.patch("/tapis/{id}")
def assigner_vol_tapis(id: int, data: TapisAssignSchema, db: Session = Depends(get_db)):
    tapis = db.query(Tapis).filter(Tapis.id == id).first()
    if not tapis:
        raise HTTPException(404, "Tapis introuvable")
    tapis.id_vol = data.id_vol
    db.commit()
    return {"message": "Vol assigné au tapis"}

@router.get("/tapis")
def liste_tapis(db: Session = Depends(get_db)):
    return [{"id": t.id, "numero": t.numero, "statut": t.statut,
             "id_vol": t.id_vol,
             "vol": t.vol.numero_vol if t.vol else None}
            for t in db.query(Tapis).all()]
class SeuilInactiviteSchema(BaseModel):
    seuil_minutes: int = 10  # configurable

@router.post("/dispositifs/verifier-inactivite")
def verifier_inactivite(data: SeuilInactiviteSchema, db: Session = Depends(get_db)):
    seuil = datetime.utcnow() - timedelta(minutes=data.seuil_minutes)
    desactives = []

    dispositifs = db.query(DispositifDetection).filter(
        DispositifDetection.actif == True
    ).all()

    for d in dispositifs:
        derniere = db.query(Detection)\
            .filter(Detection.id_dispositif == d.id)\
            .order_by(Detection.date_heure.desc())\
            .first()

        
        if derniere is None or derniere.date_heure < seuil:
            d.actif = False
            desactives.append(d.id)

    db.commit()
    return {
        "message": f"{len(desactives)} dispositif(s) désactivé(s)",
        "desactives": desactives
    }
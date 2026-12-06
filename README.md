# 🧳 BagTrack — Système de suivi de bagages aéroportuaire

Suivi des bagages de l'enregistrement au check-in jusqu'à leur récupération sur le tapis roulant, avec notification en temps réel du passager (photo + confirmation) et supervision centralisée pour les opérateurs.

Projet de Conception et de Développement (PCD) — École Nationale des Sciences de l'Informatique (ENSI), Université de la Manouba, année universitaire 2025/2026.

**Auteures :** Lyna KAMOUN, Roua HAMROUNI
**Encadrant :** Prof. Yassine JAMOUSSI

---

## 📌 Contexte

La récupération des bagages est l'une des étapes les plus stressantes d'un voyage aérien : les passagers attendent au carrousel sans information sur leurs affaires, et les opérateurs peinent à détecter et résoudre rapidement les anomalies logistiques.

BagTrack répond à ce problème en combinant **lecture de codes-barres**, **analyse visuelle** et **communication temps réel**, au sein d'une architecture web moderne, déployable sans infrastructure propriétaire.

## ✨ Fonctionnalités

### Côté passager (PWA mobile-first)
- Inscription et connexion sécurisées (JWT), avec gestion des rôles.
- **Check-in du bagage** : scan du code-barres de l'étiquette avec la caméra du smartphone, photos sous plusieurs angles, association à un vol.
- Choix du mode de détection : code-barres, visuel ou combiné.
- **Suivi en temps réel** (WebSocket) : enregistré → détecté → récupéré.
- **Notification dès la détection** sur le tapis, avec la photo capturée et un indice de confiance.
- **Confirmation ou rejet** de la détection, avec signalement d'anomalie.
- Notifications configurables : WebSocket, Web Push (VAPID) et WhatsApp (Twilio).

### Côté administrateur (tableau de bord à 5 onglets)
- **Dashboard** : indicateurs clés (taux de détection, bagages non réclamés, vols actifs).
- **Supervision** : état de chaque tapis, vol associé, caméras, bagages en cours ; activation/désactivation manuelle des dispositifs.
- **Bagages** : liste complète avec passager, vol, statut, couleur et forme.
- **Anomalies** : traitement et clôture des anomalies signalées.
- **Configuration** : CRUD des aéroports, vols, tapis et dispositifs.

### Côté système
- Analyse automatique des photos : couleur dominante, forme, caractéristiques distinctives.
- Vérification que le bagage détecté appartient bien au vol associé au tapis, et filtrage des bagages inconnus.
- Désactivation automatique d'un dispositif resté inactif au-delà d'un seuil configurable.
- Gestion de plusieurs dispositifs de détection avec routage vers le bon passager.

## 🧠 Modes de détection

| Mode | Seuil / confiance | Rôle |
|---|---|---|
| Code-barres (pyzbar) | 0,99 | Identification certaine par LPN unique |
| Détecteur d'objets (YOLOv8n) | ≥ 0,60 | Localisation du bagage (valise, sac à dos, sac à main) |
| Similarité visuelle avec localisation (CLIP) | ≥ 0,55 (cosinus) | Comparaison d'embeddings 512 dimensions |
| Similarité visuelle sans localisation (CLIP) | ≥ 0,58 (cosinus) | Seuil plus strict sur image entière |

EasyOCR (français/anglais) complète l'analyse, et OpenCV est utilisé pour la couleur (K-means) et la forme (Otsu, Canny, Hough).

## 🏗️ Architecture

Architecture n-tiers déployée avec **Docker Compose** (trois conteneurs) et un simulateur caméra exécuté sur la machine hôte :

| Composant | Image | Port | Rôle |
|---|---|---|---|
| `db` | `postgres:15` | 5433 | Base de données PostgreSQL |
| `backend` | `python:3.11-slim` | 8000 | API FastAPI + WebSocket + service de vision |
| `frontend` | `nginx:alpine` | 80 | PWA React compilée + reverse proxy |
| `camera_simulator` | hors Docker | — | Script Python autonome (accès natif à la webcam) |

Le frontend joue le rôle de reverse proxy : `/api` et `/ws` sont transmis au backend, et la base n'est accessible que depuis le réseau interne Docker.

## 🛠️ Technologies

**Backend :** Python 3.11, FastAPI, SQLAlchemy, Pydantic, python-jose (JWT), bcrypt, OpenCV, pyzbar, Ultralytics (YOLOv8n), CLIP ViT-B/32, EasyOCR, Twilio, pywebpush, NumPy
**Frontend :** React 18, Vite, React Router, Axios, html5-qrcode, WebSocket API (PWA)
**Base de données :** PostgreSQL 15 (12 tables)
**Déploiement :** Docker, Docker Compose, nginx

## 📁 Structure du projet

```
BagTrack/
├── backend/
│   ├── main.py                  # Point d'entrée, CORS, routers
│   ├── models.py                # 12 tables SQLAlchemy
│   ├── schemas.py               # Schémas Pydantic
│   ├── dependencies.py          # Authentification et rôles
│   ├── websocket_manager.py     # Connexions WebSocket par passager
│   ├── routers/                 # auth, bagages, detections, admin
│   ├── services/                # vision_service, notification_service
│   └── uploads/                 # Photos capturées
├── frontend/
│   ├── public/manifest.json
│   └── src/pages/               # Login, CheckIn, Tracking, Profil, Dashboard
├── camera_simulator/            # Simulateur de caméra (hors Docker)
└── docker-compose.yml
```

> Adapte cette arborescence si les noms de dossiers de ton dépôt sont différents.

## 🚀 Installation et lancement

**Prérequis :** Docker et Docker Compose.

```bash
git clone https://github.com/ROUA329/<nom-du-depot>.git
cd <nom-du-depot>
docker compose up --build
```

Une fois démarré :

| Service | Adresse |
|---|---|
| Application (PWA) | http://localhost |
| Documentation interactive de l'API | http://localhost:8000/docs |

Pour utiliser l'application depuis un smartphone sur le même réseau, un tunnel HTTPS est nécessaire (la caméra du navigateur exige HTTPS).

### Simulateur caméra

Le simulateur s'exécute **en dehors de Docker** pour accéder à la webcam. Il propose 3 modes : code-barres seul, combiné, image seule.

```bash
pip install opencv-python pyzbar ultralytics easyocr requests
python camera_simulator.py   # adapter au nom du script
```

### Notifications externes (optionnel)

Les notifications WhatsApp (Twilio) et Web Push (VAPID) nécessitent de configurer vos propres clés dans les variables d'environnement du backend.

## 📊 Résultats des tests

34 cas de test sur 7 modules : authentification, check-in, détection par code-barres, reconnaissance visuelle, concurrence, notifications, tableau de bord.

| Métrique | Cible | Mesuré |
|---|---|---|
| Tests réussis | — | **31 / 34 (91 %)** |
| Latence de notification WebSocket (moyenne) | < 2 s | **0,7 s** |
| Latence de notification WebSocket (pic) | < 2 s | 1,1 s |
| Lecture de code-barres (pyzbar) | > 98 % | **99,1 %** (100 essais) |
| Temps de traitement d'une image | < 3 s | **1,8 s** |
| Reconnexion WebSocket après coupure | < 10 s | < 5 s |
| Sessions simultanées isolées | 10/10 | 10/10 |

Les 3 échecs concernent uniquement la reconnaissance visuelle par embeddings CLIP en conditions non contrôlées.

## ⚠️ Limites connues

- **Reconnaissance visuelle (CLIP)** : sensible aux variations d'angle, d'éclairage et à la ressemblance entre bagages ; elle sert de complément au code-barres, pas de méthode autonome.
- **WebSocket en mémoire** : ne permet pas la mise à l'échelle horizontale du backend (migration vers Redis Pub/Sub à prévoir).
- **Tests en environnement contrôlé** : réseau WiFi local, webcam intégrée, éclairage constant.
- **RFID** : disponible dans le formulaire de check-in mais non relié à un dispositif physique.

## 🔭 Perspectives

- **Court terme :** messagerie distribuée pour la mise à l'échelle, davantage de canaux de notification.
- **Moyen terme :** fine-tuning de CLIP sur un jeu de données de bagages étiquetés, pour mieux distinguer des bagages similaires.
- **Long terme :** intégration physique du RFID, conformément aux recommandations IATA RP1740c.

## 📷 Captures d'écran

> Ajoute ici des captures de la page de check-in, du suivi en temps réel et du tableau de bord administrateur.

## 👩‍💻 Auteures

- **Roua HAMROUNI** — [GitHub](https://github.com/ROUA329) · roua.hamrouni@ensi-uma.tn
- **Lyna KAMOUN**

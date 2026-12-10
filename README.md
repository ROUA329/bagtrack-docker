# 🧳 BagTrack — Airport Baggage Tracking System

Tracking baggage from check-in to retrieval at the baggage carousel, with real-time passenger notifications (photo + confirmation) and centralized operator supervision.

## 📌 Context

Baggage retrieval is one of the most stressful stages of air travel: passengers wait at the carousel without information about their belongings, while operators struggle to quickly detect and resolve logistical anomalies.

BagTrack addresses this problem by combining **barcode scanning**, **visual analysis**, and **real-time communication** within a modern web architecture that can be deployed without proprietary infrastructure.

## ✨ Features

### Passenger Side (Mobile-First PWA)

- Secure registration and login (JWT), with role management.
- **Baggage check-in**: scanning the baggage tag barcode using the smartphone camera, taking photos from multiple angles, and associating the baggage with a flight.
- Detection mode selection: barcode, visual, or combined.
- **Real-time tracking** (WebSocket): registered → detected → retrieved.
- **Notification upon detection** on the carousel, including the captured photo and a confidence score.
- **Detection confirmation or rejection**, with anomaly reporting.
- Configurable notifications: WebSocket, Web Push (VAPID), and WhatsApp (Twilio).

### Administrator Side (5-Tab Dashboard)

- **Dashboard**: key indicators (detection rate, unclaimed baggage, active flights).
- **Supervision**: status of each carousel, associated flight, cameras, and baggage in progress; manual activation/deactivation of devices.
- **Baggage**: complete list including passenger, flight, status, color, and shape.
- **Anomalies**: processing and closure of reported anomalies.
- **Configuration**: CRUD operations for airports, flights, carousels, and devices.

### System Side

- Automatic photo analysis: dominant color, shape, and distinctive features.
- Verification that detected baggage belongs to the flight associated with the carousel, and filtering of unknown baggage.
- Automatic deactivation of a device that remains inactive beyond a configurable threshold.
- Management of multiple detection devices with routing to the correct passenger.

## 🧠 Detection Modes

| Mode | Threshold / Confidence | Role |
|---|---|---|
| Barcode (pyzbar) | 0.99 | Reliable identification using a unique LPN |
| Object Detector (YOLOv8n) | ≥ 0.60 | Baggage localization (suitcase, backpack, handbag) |
| Visual Similarity with Localization (CLIP) | ≥ 0.55 (cosine) | Comparison of 512-dimensional embeddings |
| Visual Similarity without Localization (CLIP) | ≥ 0.58 (cosine) | Stricter threshold on the entire image |

EasyOCR (French/English) complements the analysis, and OpenCV is used for color extraction (K-means) and shape analysis (Otsu, Canny, Hough).

## 🏗️ Architecture

A three-tier architecture deployed using **Docker Compose** (three containers), with a camera simulator running on the host machine:

| Component | Image | Port | Role |
|---|---|---|---|
| `db` | `postgres:15` | 5433 | PostgreSQL database |
| `backend` | `python:3.11-slim` | 8000 | FastAPI API + WebSocket + vision service |
| `frontend` | `nginx:alpine` | 80 | Compiled React PWA + reverse proxy |
| `camera_simulator` | Outside Docker | — | Standalone Python script (native webcam access) |

The frontend acts as a reverse proxy: `/api` and `/ws` are forwarded to the backend, and the database is only accessible through the internal Docker network.

## 🛠️ Technologies

**Backend:** Python 3.11, FastAPI, SQLAlchemy, Pydantic, python-jose (JWT), bcrypt, OpenCV, pyzbar, Ultralytics (YOLOv8n), CLIP ViT-B/32, EasyOCR, Twilio, pywebpush, NumPy

**Frontend:** React 18, Vite, React Router, Axios, html5-qrcode, WebSocket API (PWA)

**Database:** PostgreSQL 15 (12 tables)

**Deployment:** Docker, Docker Compose, nginx

## 📁 Project Structure

```text
BagTrack/
├── backend/
│   ├── main.py                  # Entry point, CORS, routers
│   ├── models.py                # 12 SQLAlchemy tables
│   ├── schemas.py               # Pydantic schemas
│   ├── dependencies.py          # Authentication and roles
│   ├── websocket_manager.py     # WebSocket connections by passenger
│   ├── routers/                 # auth, baggage, detections, admin
│   ├── services/                # vision_service, notification_service
│   └── uploads/                  # Captured photos
├── frontend/
│   ├── public/manifest.json
│   └── src/pages/               # Login, CheckIn, Tracking, Profile, Dashboard
├── camera_simulator/            # Camera simulator (outside Docker)
└── docker-compose.yml
```

> Adapt this directory structure if the folder names in your repository are different.

## 🚀 Installation and Launch

**Prerequisites:** Docker and Docker Compose.

```bash
git clone https://github.com/ROUA329/<repository-name>.git
cd <repository-name>
docker compose up --build
```

Once started:

| Service | URL |
|---|---|
| Application (PWA) | http://localhost |
| Interactive API documentation | http://localhost:8000/docs |

To use the application from a smartphone on the same network, an HTTPS tunnel is required (the browser camera requires HTTPS).

### Camera Simulator

The simulator runs **outside Docker** to access the webcam. It provides 3 modes: barcode-only, combined, and image-only.

```bash
pip install opencv-python pyzbar ultralytics easyocr requests
python camera_simulator.py   # adapt to the script name
```

### External Notifications (Optional)

WhatsApp notifications (Twilio) and Web Push (VAPID) require configuring your own keys in the backend environment variables.

## 📊 Test Results

34 test cases across 7 modules: authentication, check-in, barcode detection, visual recognition, concurrency, notifications, and dashboard.

| Metric | Target | Measured |
|---|---|---|
| Successful tests | — | **31 / 34 (91%)** |
| WebSocket notification latency (average) | < 2 s | **0.7 s** |
| WebSocket notification latency (peak) | < 2 s | 1.1 s |
| Barcode reading (pyzbar) | > 98% | **99.1%** (100 trials) |
| Image processing time | < 3 s | **1.8 s** |
| WebSocket reconnection after disconnection | < 10 s | < 5 s |
| Isolated concurrent sessions | 10/10 | 10/10 |

The 3 failures concern only visual recognition using CLIP embeddings under uncontrolled conditions.

## 👩‍💻 Author

- **Roua HAMROUNI** — [GitHub](https://github.com/ROUA329) · roua.hamrouni@ensi-uma.tn

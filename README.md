# 🧳 BagTrack: Smart Airport Baggage Tracking

A full-stack web application that identifies luggage by comparing **passenger photos** with **camera images**.

## 🎯 Results
- Barcode recognition accuracy: **99.1%**
- Processing time: **1.8 s per image**

## 🧠 How it works
1. Luggage detection with **YOLO**
2. Visual matching with **CLIP embeddings** and **cosine similarity**
3. Barcode reading with **EasyOCR**
4. Results shown in a web app (PWA)

## 🏗️ Tech Stack
FastAPI · PostgreSQL · React (PWA) · Docker

## 🚀 Getting Started
```bash
git clone https://github.com/ROUA329/bagtrack-docker.git
cd bagtrack-docker
docker compose up --build
# Frontend: http://localhost:TODO  |  API docs: http://localhost:TODO/docs
```

## 📸 Screenshots
<!-- TODO -->

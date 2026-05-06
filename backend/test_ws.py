
import asyncio
import websockets

TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxIiwiZW1haWwiOiJ0ZXN0QHRlc3QuY29tIiwiZXhwIjoxNzc1NTU2NzQ0fQ.0snKpAM_iC6Jff0NoTsJns3fSiQCnvbyt_k_IuZXKL8"

async def test():
    uri = f"ws://localhost:8000/ws/{TOKEN}"
    async with websockets.connect(uri) as ws:
        print("✅ Connecté ! En attente de notifications...")
        while True:
            msg = await ws.recv()
            print(f"📦 Notification reçue : {msg}")

asyncio.run(test())
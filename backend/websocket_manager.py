from fastapi import WebSocket, WebSocketDisconnect
from typing import Dict
from auth_utils import decode_ws_token

class WebSocketManager:
    def __init__(self):
        self.connexions_actives: Dict[int, WebSocket] = {}

    async def connecter(self, websocket: WebSocket, token: str) -> int | None:
        """
        Valide le token WS AVANT d'accepter la connexion.
        Retourne le passager_id si valide, None sinon.
        """
        payload = decode_ws_token(token)
        if not payload:
            await websocket.close(code=4001)  
            print("[WS] ❌ Token invalide — connexion refusée")
            return None

        passager_id = payload.get("passager_id")
        if not passager_id:
            await websocket.close(code=4001)
            return None

        await websocket.accept()
        self.connexions_actives[passager_id] = websocket
        print(f"[WS] ✅ Passager {passager_id} connecté")
        return passager_id

    def deconnecter(self, passager_id: int):
        if passager_id in self.connexions_actives:
            del self.connexions_actives[passager_id]
            print(f"[WS] Passager {passager_id} déconnecté")

    async def envoyer_notification(self, passager_id: int, message: dict):
        if passager_id in self.connexions_actives:
            websocket = self.connexions_actives[passager_id]
            try:
                await websocket.send_json(message)
                print(f"[WS] Notification envoyée → passager {passager_id}")
            except Exception as e:
                print(f"[WS] Erreur envoi : {e}")
                self.deconnecter(passager_id)

manager = WebSocketManager()
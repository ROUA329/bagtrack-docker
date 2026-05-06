import os
import json
from pywebpush import webpush, WebPushException

from twilio.rest import Client as TwilioClient

import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart



VAPID_PRIVATE_KEY = os.getenv("VAPID_PRIVATE_KEY", "")
VAPID_PUBLIC_KEY  = os.getenv("VAPID_PUBLIC_KEY", "")
VAPID_CLAIMS      = {"sub": os.getenv("VAPID_CLAIMS_EMAIL", "mailto:bagtrack@ensi.tn")}



TWILIO_ACCOUNT_SID   = os.getenv("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN    = os.getenv("TWILIO_AUTH_TOKEN", "")
TWILIO_FROM_PHONE    = os.getenv("TWILIO_FROM_PHONE", "")
TWILIO_WHATSAPP_FROM = os.getenv("TWILIO_WHATSAPP_FROM", "")


SMTP_HOST     = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT     = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER     = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
EMAIL_FROM    = os.getenv("EMAIL_FROM", SMTP_USER)




def envoyer_web_push(subscription: dict, titre: str, corps: str) -> bool:
    if not subscription or not VAPID_PRIVATE_KEY:
        print("[WebPush] Clé VAPID manquante ou abonnement vide")
        return False

    payload = json.dumps({
        "title": titre,
        "body":  corps,
        "icon":  "/logo.png",
        "badge": "/badge.png",
        "tag":   "bagtrack-detection",
        "renotify": True,
    })

    try:
        webpush(
            subscription_info=subscription,
            data=payload,
            vapid_private_key=VAPID_PRIVATE_KEY,
            vapid_claims=VAPID_CLAIMS,
        )
        print(f"[WebPush] ✓ → {subscription.get('endpoint','?')[:60]}...")
        return True

    except WebPushException as e:
        if e.response and e.response.status_code == 410:
            print("[WebPush] Abonnement expiré (410) — à supprimer en base")
            raise
        print(f"[WebPush] Erreur : {e}")
        return False

    except Exception as e:
        print(f"[WebPush] Erreur inattendue : {e}")
        return False



def envoyer_sms(telephone: str, corps: str) -> bool:
    if not all([TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM_PHONE]):
        print("[SMS] Configuration Twilio incomplète")
        return False
    if not telephone:
        print("[SMS] Numéro de téléphone manquant")
        return False

    try:
        client = TwilioClient(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        message = client.messages.create(
            body=corps,
            from_=TWILIO_FROM_PHONE,
            to=telephone,
        )
        print(f"[SMS] ✓ SID={message.sid} → {telephone}")
        return True

    except Exception as e:
        print(f"[SMS] Erreur : {e}")
        return False



def envoyer_whatsapp(telephone: str, corps: str) -> bool:
    if not all([TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_WHATSAPP_FROM]):
        print("[WhatsApp] Configuration Twilio incomplète")
        return False
    if not telephone:
        print("[WhatsApp] Numéro manquant")
        return False

    try:
        client = TwilioClient(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        message = client.messages.create(
            body=corps,
            from_=TWILIO_WHATSAPP_FROM,
            to=f"whatsapp:{telephone}",
        )
        print(f"[WhatsApp] ✓ SID={message.sid} → {telephone}")
        return True

    except Exception as e:
        print(f"[WhatsApp] Erreur : {e}")
        return False




def envoyer_email(destinataire: str, titre: str, corps: str) -> bool:
    if not all([SMTP_HOST, SMTP_USER, SMTP_PASSWORD]):
        print("[Email] Configuration SMTP incomplète")
        return False
    if not destinataire:
        print("[Email] Adresse email manquante")
        return False

    corps_html = f"""
    <html><body style="font-family:Arial,sans-serif;max-width:600px;margin:auto">
      <div style="background:#1e40af;padding:20px;border-radius:8px 8px 0 0">
        <h2 style="color:white;margin:0">✈️ BagTrack — Notification</h2>
      </div>
      <div style="background:#f8fafc;padding:24px;border:1px solid #e2e8f0;border-top:none;border-radius:0 0 8px 8px">
        <h3 style="color:#1e293b">{titre}</h3>
        <p style="color:#475569;font-size:16px">{corps}</p>
        <hr style="border:none;border-top:1px solid #e2e8f0;margin:24px 0">
        <p style="color:#94a3b8;font-size:12px">BagTrack</p>
      </div>
    </body></html>
    """

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"[BagTrack] {titre}"
    msg["From"]    = EMAIL_FROM
    msg["To"]      = destinataire
    msg.attach(MIMEText(corps, "plain", "utf-8"))
    msg.attach(MIMEText(corps_html, "html", "utf-8"))

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as server:
            server.ehlo()
            server.starttls()
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.sendmail(EMAIL_FROM, destinataire, msg.as_string())
        print(f"[Email] ✓ → {destinataire}")
        return True

    except Exception as e:
        print(f"[Email] Erreur : {e}")
        return False



def notifier_passager(passager, titre: str, corps: str) -> dict:
    resultats = {
        "web_push":  False,
        "sms":       False,
        "whatsapp":  False,
        "email":     False,
    }


    if getattr(passager, "push_subscription", None) and getattr(passager, "notif_push", True):
        try:
            sub = json.loads(passager.push_subscription)
            resultats["web_push"] = envoyer_web_push(sub, titre, corps)
        except Exception as e:
            print(f"[notifier] WebPush parse error passager {passager.id}: {e}")

    if getattr(passager, "telephone", None) and getattr(passager, "notif_sms", True):
        resultats["sms"] = envoyer_sms(passager.telephone, f"{titre}\n{corps}")
    if getattr(passager, "telephone", None) and getattr(passager, "whatsapp_optin", False) and getattr(passager, "notif_whatsapp", True):
        resultats["whatsapp"] = envoyer_whatsapp(passager.telephone, f"*{titre}*\n{corps}")

    if getattr(passager, "email", None) and getattr(passager, "notif_email", True):
        resultats["email"] = envoyer_email(passager.email, titre, corps)
    canaux_ok = [k for k, v in resultats.items() if v]
    print(f"[notifier] Passager {passager.id} — canaux OK : {canaux_ok or 'aucun'}")
    return resultats
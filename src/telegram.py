import os
from dotenv import load_dotenv
import requests

load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")


def send_telegram_message(text: str):
    if not BOT_TOKEN or not CHAT_ID:
        print("[TELEGRAM] Missing credentials, skipping")
        return

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    payload = {
    "chat_id": CHAT_ID,
    "text": text
    }


    try:
        r = requests.post(url, data=payload, timeout=10)
        r.raise_for_status()
        print("[TELEGRAM] Message sent")
    except Exception as e:
        if hasattr(e, "response") and e.response is not None:
            print("[TELEGRAM] Response:", e.response.text)
        print(f"[TELEGRAM] Failed to send message: {e}")

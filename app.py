
import os
import hmac
import hashlib
import logging
import requests

from flask import Flask, request, jsonify

app = Flask(__name__)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

VERIFY_TOKEN = os.environ.get("VERIFY_TOKEN", "")
PAGE_ACCESS_TOKEN = os.environ.get("PAGE_ACCESS_TOKEN", "")
APP_SECRET = os.environ.get("APP_SECRET", "")
GRAPH_API_VERSION = os.environ.get("GRAPH_API_VERSION", "v24.0")

REPLY_TEXT = "مرحباً بك! 👋 أدخل رقم هاتفك 📱"

def check_signature(raw_body):
    if not APP_SECRET:
        logger.error("APP_SECRET is missing in Render.")
        return False

    received = request.headers.get("X-Hub-Signature-256", "")

    if not received.startswith("sha256="):
        return False

    expected = "sha256=" + hmac.new(
        APP_SECRET.encode("utf-8"),
        raw_body,
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(expected, received)


def send_message(recipient_id, text):
    if not PAGE_ACCESS_TOKEN:
        logger.error("PAGE_ACCESS_TOKEN is missing.")
        return

    url = (
        f"https://graph.facebook.com/"
        f"{GRAPH_API_VERSION}/me/messages"
    )

    payload = {
        "recipient": {"id": recipient_id},
        "messaging_type": "RESPONSE",
        "message": {"text": text}
    }

    response = requests.post(
        url,
        params={"access_token": PAGE_ACCESS_TOKEN},
        json=payload,
        timeout=20
    )

    if response.ok:
        logger.info("Reply sent successfully.")
    else:
        logger.error(
            "Meta API error %s: %s",
            response.status_code,
            response.text
        )


@app.get("/")
def home():
    return "بوت ديجيزي ماسنجر يعمل الآن! 🤖", 200


@app.get("/webhook")
def verify_webhook():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")

    if (
        mode == "subscribe"
        and VERIFY_TOKEN
        and token
        and hmac.compare_digest(token, VERIFY_TOKEN)
    ):
        logger.info("Webhook verification successful.")
        return challenge or "", 200

    return "Verification failed", 403


@app.post("/webhook")
def receive_webhook():
    raw_body = request.get_data()

    if not check_signature(raw_body):
        logger.warning("Webhook signature verification failed.")
        return "Invalid signature", 403

    data = request.get_json(silent=True) or {}

    if data.get("object") != "page":
        return jsonify({"status": "ignored"}), 200

    for entry in data.get("entry", []):
        for event in entry.get("messaging", []):

            if event.get("message", {}).get("is_echo"):
                continue

            sender_id = event.get("sender", {}).get("id")
            message = event.get("message", {})

            if not sender_id:
                continue

            if message.get("text") or message.get("attachments"):
                try:
                    send_message(sender_id, REPLY_TEXT)
                except requests.RequestException:
                    logger.exception("Failed to send reply.")

    return jsonify({"status": "ok"}), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    app.run(host="0.0.0.0", port=port)

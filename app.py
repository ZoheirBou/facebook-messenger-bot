"""
Facebook Messenger auto-reply webhook
- Replies to every incoming message: "أدخل رقم هاتفك 📱"
- Does NOT request or collect OTP / verification codes.
- Configure the environment variables before deployment.
"""

import os
import hmac
import hashlib
import logging
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

VERIFY_TOKEN = os.environ.get("VERIFY_TOKEN", "")
PAGE_ACCESS_TOKEN = os.environ.get("PAGE_ACCESS_TOKEN", "")
APP_SECRET = os.environ.get("APP_SECRET", "")
GRAPH_API_VERSION = os.environ.get("GRAPH_API_VERSION", "v23.0")
REPLY_TEXT = "أدخل رقم هاتفك 📱"


def check_signature(raw_body: bytes) -> bool:
    """Verify that webhook events were sent by Meta."""
    if not APP_SECRET:
        return False
    received = request.headers.get("X-Hub-Signature-256", "")
    if not received.startswith("sha256="):
        return False
    digest = hmac.new(
        APP_SECRET.encode("utf-8"),
        raw_body,
        hashlib.sha256
    ).hexdigest()
    expected = "sha256=" + digest
    return hmac.compare_digest(expected, received)


def send_message(recipient_id: str, text: str) -> None:
    if not PAGE_ACCESS_TOKEN:
        logging.error("PAGE_ACCESS_TOKEN is not configured.")
        return

    url = (
        f"https://graph.facebook.com/{GRAPH_API_VERSION}/me/messages"
        f"?access_token={PAGE_ACCESS_TOKEN}"
    )
    payload = {
        "recipient": {"id": recipient_id},
        "messaging_type": "RESPONSE",
        "message": {"text": text}
    }

    response = requests.post(url, json=payload, timeout=15)
    if not response.ok:
        logging.error("Meta send error %s: %s",
                      response.status_code, response.text)


@app.get("/")
def home():
    return (
        "Messenger auto-reply is running. "
        "Configure the Meta webhook at /webhook."
    ), 200


@app.get("/webhook")
def verify_webhook():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")

    if mode == "subscribe" and token and hmac.compare_digest(
        token, VERIFY_TOKEN
    ):
        return challenge or "", 200

    return "Verification failed", 403


@app.post("/webhook")
def receive_webhook():
    raw_body = request.get_data()

    if not check_signature(raw_body):
        return "Invalid signature", 403

    data = request.get_json(silent=True) or {}
    if data.get("object") != "page":
        return jsonify({"status": "ignored"}), 200

    for entry in data.get("entry", []):
        for event in entry.get("messaging", []):
            # Ignore delivery/read receipts and messages sent by the page.
            if event.get("message", {}).get("is_echo"):
                continue

            sender_id = event.get("sender", {}).get("id")
            message = event.get("message", {})

            if sender_id and (message.get("text") or message.get("attachments")):
                try:
                    send_message(sender_id, REPLY_TEXT)
                except requests.RequestException:
                    logging.exception("Could not send Messenger reply")

    # Meta expects a quick HTTP 200 response.
    return jsonify({"status": "ok"}), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    app.run(host="0.0.0.0", port=port)

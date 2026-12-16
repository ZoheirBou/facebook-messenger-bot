
import os
import requests
from flask import Flask, request

app = Flask(__name__)

PAGE_ACCESS_TOKEN = os.getenv("PAGE_ACCESS_TOKEN")
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN")
GRAPH_API_VERSION = os.getenv("GRAPH_API_VERSION", "v24.0")

API_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}/me/messages"

FACEBOOK_URLS = [
    "https://www.facebook.com/profile.php?id=61586856437485",
    "https://www.facebook.com/profile.php?id=61583552454935"
]

def send_message(user_id, message):
    if not PAGE_ACCESS_TOKEN:
        return

    requests.post(
        API_URL,
        params={"access_token": PAGE_ACCESS_TOKEN},
        json={
            "recipient": {"id": user_id},
            "message": {"text": message}
        },
        timeout=15
    )

def send_buttons(user_id):
    if not PAGE_ACCESS_TOKEN:
        return

    requests.post(
        API_URL,
        params={"access_token": PAGE_ACCESS_TOKEN},
        json={
            "recipient": {"id": user_id},
            "message": {
                "attachment": {
                    "type": "template",
                    "payload": {
                        "template_type": "button",
                        "text": "مرحباً بك في خدمات Djezzy 🇩🇿",
                        "buttons": [
                            {
                                "type": "postback",
                                "title": "ابدأ",
                                "payload": "START"
                            },
                            {
                                "type": "web_url",
                                "title": "تطبيق Djezzy",
                                "url": "https://www.djezzy.dz/"
                            }
                        ]
                    }
                }
            }
        },
        timeout=15
    )

def show_follow(user_id):
    send_message(
        user_id,
        "قبل المتابعة، يمكنك زيارة الحسابين التاليين:\n"
        + "\n".join(FACEBOOK_URLS)
        + "\n\nبعد ذلك اضغط على تم."
    )

    send_message(user_id, "اكتب تم للانتقال إلى قائمة الخدمات.")

def show_menu(user_id):
    send_message(
        user_id,
        "📱 قائمة خدمات Djezzy:\n\n"
        "1 - معلومات الشريحة\n"
        "2 - معرفة الرصيد\n"
        "3 - Walk & Win\n"
        "4 - Shake\n"
        "5 - العروض المفعلة\n"
        "6 - المساعدة\n\n"
        "أرسل رقم الخدمة المطلوبة."
    )

def handle_text(user_id, text):
    text = text.strip().lower()

    if text in ["تم", "done"]:
        show_menu(user_id)

    elif text in ["1", "2", "3", "4", "5", "6"]:
        services = {
            "1": "لمعلومات الشريحة، افتح تطبيق Djezzy الرسمي.",
            "2": "لمعرفة رصيدك، استعمل تطبيق Djezzy الرسمي.",
            "3": "لمتابعة Walk & Win، افتح تطبيق Djezzy.",
            "4": "لخدمة Shake، استعمل تطبيق Djezzy.",
            "5": "لمشاهدة العروض المفعلة، افتح تطبيق Djezzy.",
            "6": "مرحباً، يمكنك مراسلتنا لطلب المساعدة."
        }
        send_message(user_id, services[text])

    else:
        send_buttons(user_id)

@app.route("/", methods=["GET"])
def home():
    return "Djezzy Messenger Bot is running!"

@app.route("/webhook", methods=["GET"])
def verify():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")

    if mode == "subscribe" and token == VERIFY_TOKEN:
        return challenge, 200

    return "Verification failed", 403

@app.route("/webhook", methods=["POST"])
def webhook():
    data = request.get_json(silent=True) or {}

    if data.get("object") == "page":
        for entry in data.get("entry", []):
            for event in entry.get("messaging", []):
                sender = event.get("sender", {}).get("id")

                if not sender:
                    continue

                if event.get("message", {}).get("is_echo"):
                    continue

                if event.get("postback", {}).get("payload") == "START":
                    show_follow(sender)
                    continue

                message = event.get("message", {})
                text = message.get("text", "")

                if text:
                    handle_text(sender, text)

    return "EVENT_RECEIVED", 200


import os
import hmac
import hashlib
import logging
import random
import re
import requests

from flask import Flask, request

app = Flask(__name__)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s: %(message)s"
)

# إعدادات Meta
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "")
PAGE_ACCESS_TOKEN = os.getenv("PAGE_ACCESS_TOKEN", "")
APP_SECRET = os.getenv("APP_SECRET", "")
GRAPH_VERSION = os.getenv("GRAPH_API_VERSION", "v23.0")

# روابط الصفحات
PAGE1 = "https://www.facebook.com/profile.php?id=61586856437485"
PAGE2 = "https://www.facebook.com/profile.php?id=61583552454935"
DEVELOPER = "https://www.facebook.com/profile.php?id=61593691683164"

# حفظ حالة المستخدمين مؤقتاً
users = {}


# =========================
# إرسال رسالة نصية
# =========================

def send_message(user_id, message):
    if not PAGE_ACCESS_TOKEN:
        logging.error("PAGE_ACCESS_TOKEN is missing")
        return False

    url = f"https://graph.facebook.com/{GRAPH_VERSION}/me/messages"

    headers = {
        "Authorization": f"Bearer {PAGE_ACCESS_TOKEN}",
        "Content-Type": "application/json"
    }

    payload = {
        "recipient": {"id": user_id},
        "message": {"text": message}
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=20
        )

        logging.info("META STATUS: %s", response.status_code)

        if not response.ok:
            logging.error("META RESPONSE: %s", response.text)
            return False

        return True

    except requests.RequestException:
        logging.exception("MESSAGE SEND ERROR")
        return False


# =========================
# إرسال أزرار
# =========================

def send_buttons(user_id, message, buttons):
    url = f"https://graph.facebook.com/{GRAPH_VERSION}/me/messages"

    headers = {
        "Authorization": f"Bearer {PAGE_ACCESS_TOKEN}",
        "Content-Type": "application/json"
    }

    payload = {
        "recipient": {"id": user_id},
        "message": {
            "attachment": {
                "type": "template",
                "payload": {
                    "template_type": "button",
                    "text": message[:640],
                    "buttons": buttons[:3]
                }
            }
        }
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=20
        )

        logging.info("BUTTON STATUS: %s", response.status_code)

        if not response.ok:
            logging.error("BUTTON RESPONSE: %s", response.text)
            return False

        return True

    except requests.RequestException:
        logging.exception("BUTTON ERROR")
        return False


# =========================
# إرسال قوائم الاختيار
# =========================

def send_quick_replies(user_id, message, choices):
    url = f"https://graph.facebook.com/{GRAPH_VERSION}/me/messages"

    headers = {
        "Authorization": f"Bearer {PAGE_ACCESS_TOKEN}",
        "Content-Type": "application/json"
    }

    replies = []

    for title, payload in choices[:13]:
        replies.append({
            "content_type": "text",
            "title": title[:20],
            "payload": payload
        })

    data = {
        "recipient": {"id": user_id},
        "message": {
            "text": message,
            "quick_replies": replies
        }
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            json=data,
            timeout=20
        )

        logging.info("QUICK STATUS: %s", response.status_code)

        if not response.ok:
            logging.error("QUICK RESPONSE: %s", response.text)
            return False

        return True

    except requests.RequestException:
        logging.exception("QUICK REPLY ERROR")
        return False


# =========================
# بداية البوت
# =========================

def start(user_id):
    users[user_id] = "page1"

    greetings = [
        "مرحباً بك 👋 أهلاً وسهلاً!",
        "أهلاً بك في بوت عروض الإنترنت 📱",
        "مرحباً! تابع الخطوات للحصول على قائمة الخدمات 🎁"
    ]

    send_message(user_id, random.choice(greetings))

    send_buttons(
        user_id,
        "المرحلة الأولى: افتح الصفحة الأولى ثم اضغط أنهيت.",
        [
            {
                "type": "web_url",
                "url": PAGE1,
                "title": "الصفحة الأولى"
            },
            {
                "type": "postback",
                "title": "أنهيت",
                "payload": "PAGE1_DONE"
            }
        ]
    )


# =========================
# المرحلة الثانية
# =========================

def second_page(user_id):
    users[user_id] = "page2"

    send_buttons(
        user_id,
        "المرحلة الثانية: افتح الصفحة الثانية ثم اضغط أنهيت.",
        [
            {
                "type": "web_url",
                "url": PAGE2,
                "title": "الصفحة الثانية"
            },
            {
                "type": "postback",
                "title": "أنهيت",
                "payload": "PAGE2_DONE"
            }
        ]
    )


# =========================
# طلب رقم الهاتف
# =========================

def ask_phone(user_id):
    users[user_id] = "phone"

    send_message(
        user_id,
        "أدخل رقم هاتفك 📱\n"
        "يجب أن يتكون من 10 أرقام ويبدأ بـ05 أو 07."
    )


# =========================
# القائمة الرئيسية
# =========================

def main_menu(user_id):
    number = users.get(user_id + "_number", "")

    if number.startswith("07"):
        show_djezzy(user_id)

    elif number.startswith("05"):
        show_ooredoo(user_id)

    else:
        ask_phone(user_id)


# =========================
# قائمة جيزي
# =========================

def show_djezzy(user_id):
    users[user_id] = "menu"

    send_quick_replies(
        user_id,
        "مرحباً بك في قائمة جيزي 🟠\nاختر الخدمة:",
        [
            ("تفعيل 2G", "D_2G"),
            ("الرصيد", "D_BALANCE"),
            ("عروض الإنترنت", "D_OFFERS"),
            ("إرسال دعوة", "D_INVITE"),
            ("فحص دعوة", "D_CHECK"),
            ("6GB الجمعة", "D_FRIDAY"),
            ("الدعم", "SUPPORT"),
            ("الرئيسية", "HOME")
        ]
    )


# =========================
# قائمة أوريدو
# =========================

def show_ooredoo(user_id):
    users[user_id] = "menu"

    send_quick_replies(
        user_id,
        "مرحباً بك في قائمة أوريدو 🔴\nاختر الخدمة:",
        [
            ("هدية يومية", "O_DAILY"),
            ("هدية إضافية", "O_GIFT"),
            ("سناب شات", "O_SNAP"),
            ("5G", "O_5G"),
            ("الدعم", "SUPPORT"),
            ("الرئيسية", "HOME")
        ]
    )


# =========================
# رسائل الخدمات
# =========================

def service_info(user_id, service):

    if service == "D_2G":

        message = (
            "تعذّر تفعيل عرض 2 جيغا ❌\n\n"
            "الشرط: تفعيل عرض إنترنت بقيمة 100 دج أو أكثر، "
            "مرة واحدة على الأقل خلال الشهر الجاري.\n\n"
            "بعد استيفاء الشرط، أعد المحاولة من القائمة."
        )

    else:

        message = (
            "حدث خطأ ❗\n"
            "السيرفر غير متاح في الوقت الحالي 📶\n"
            "يرجى التواصل مع المطور إذا استمرت المشكلة."
        )

    send_message(user_id, message)

    send_quick_replies(
        user_id,
        "اختر ماذا تريد:",
        [
            ("القائمة الرئيسية", "HOME"),
            ("الدعم", "SUPPORT")
        ]
    )


# =========================
# الدعم والمساعدة
# =========================

def support(user_id):
    users[user_id] = "support"

    send_quick_replies(
        user_id,
        "مركز المساعدة والدعم 🛠️",
        [
            ("المساعدة", "HELP"),
            ("الإبلاغ عن مشكلة", "REPORT"),
            ("التواصل مع المطور", "DEVELOPER"),
            ("الرئيسية", "HOME")
        ]
    )


def help_user(user_id):
    send_message(
        user_id,
        "للمساعدة:\n"
        "1- اختر الخدمة المناسبة.\n"
        "2- اتبع التعليمات الظاهرة.\n"
        "3- لا ترسل رمز OTP أو كلمة المرور لأي شخص."
    )


def report_problem(user_id):
    users[user_id] = "report"

    send_message(
        user_id,
        "اكتب وصف المشكلة في رسالة واحدة.\n"
        "لا ترسل كلمة مرور أو رمز تحقق."
    )


def contact_developer(user_id):
    send_buttons(
        user_id,
        "للتواصل مع المطور اضغط الزر:",
        [
            {
                "type": "web_url",
                "url": DEVELOPER,
                "title": "حساب المطور"
            }
        ]
    )


# =========================
# معالجة الأزرار
# =========================

def handle_choice(user_id, payload):

    if payload == "PAGE1_DONE":
        second_page(user_id)
        return

    if payload == "PAGE2_DONE":
        ask_phone(user_id)
        return

    if payload == "HOME":
        main_menu(user_id)
        return

    if payload == "SUPPORT":
        support(user_id)
        return

    if payload == "HELP":
        help_user(user_id)
        support(user_id)
        return

    if payload == "REPORT":
        report_problem(user_id)
        return

    if payload == "DEVELOPER":
        contact_developer(user_id)
        return

    services = [
        "D_2G",
        "D_BALANCE",
        "D_OFFERS",
        "D_INVITE",
        "D_CHECK",
        "D_FRIDAY",
        "O_DAILY",
        "O_GIFT",
        "O_SNAP",
        "O_5G"
    ]

    if payload in services:
        service_info(user_id, payload)
        return


# =========================
# معالجة الرسائل النصية
# =========================

def handle_text(user_id, message):

    message = message.strip()

    if not message:
        return

    state = users.get(user_id)

    if message.lower() in ("ابدأ", "start", "مرحبا", "القائمة"):
        start(user_id)
        return

    if state == "page1":
        send_message(
            user_id,
            "افتح الصفحة الأولى ثم اضغط زر أنهيت."
        )
        return

    if state == "page2":
        send_message(
            user_id,
            "افتح الصفحة الثانية ثم اضغط زر أنهيت."
        )
        return

    if state == "phone":

        if not re.fullmatch(r"0[57][0-9]{8}", message):
            send_message(
                user_id,
                "الرقم غير صحيح ❌\n"
                "أدخل 10 أرقام تبدأ بـ05 أو 07."
            )
            return

        users[user_id + "_number"] = message

        send_message(
            user_id,
            "تم قبول صيغة الرقم بنجاح ✅"
        )

        if message.startswith("07"):
            show_djezzy(user_id)
        else:
            show_ooredoo(user_id)

        return

    if state == "report":
        logging.info(
            "A problem report was received from a user."
        )

        send_message(
            user_id,
            "تم استلام وصف المشكلة. "
            "يمكنك التواصل مع المطور من مركز الدعم."
        )

        support(user_id)
        return

    if state == "menu":
        send_message(
            user_id,
            "من فضلك اختر خدمة من الأزرار الموجودة أسفل الرسالة."
        )
        return

    start(user_id)


# =========================
# التحقق من توقيع Meta
# =========================

def signature_ok(raw_body):

    if not APP_SECRET:
        logging.error("APP_SECRET is missing")
        return False

    signature = request.headers.get(
        "X-Hub-Signature-256", ""
    )

    if not signature.startswith("sha256="):
        return False

    expected = hmac.new(
        APP_SECRET.encode("utf-8"),
        raw_body,
        hashlib.sha256
    ).hexdigest()

    received = signature.split("=", 1)[1]

    return hmac.compare_digest(expected, received)


# =========================
# الصفحة الرئيسية
# =========================

@app.route("/", methods=["GET"])
def home():
    return "Messenger Bot is running!", 200


# =========================
# التحقق من Webhook
# =========================

@app.route("/webhook", methods=["GET"])
def verify_webhook():

    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")

    if mode == "subscribe" and token == VERIFY_TOKEN:
        return challenge or "", 200

    return "Verification failed", 403


# =========================
# استقبال رسائل فيسبوك
# =========================

@app.route("/webhook", methods=["POST"])
def webhook():

    raw_body = request.get_data()

    if not signature_ok(raw_body):
        logging.warning("Invalid webhook signature")
        return "Invalid signature", 403

    data = request.get_json(silent=True) or {}

    if data.get("object") != "page":
        return "Not a page event", 404

    for entry in data.get("entry", []):

        for event in entry.get("messaging", []):

            sender = event.get(
                "sender", {}
            ).get("id")

            if not sender:
                continue

            if event.get("message", {}).get("is_echo"):
                continue

            if "postback" in event:
                payload = event["postback"].get(
                    "payload", ""
                )
                handle_choice(sender, payload)
                continue

            message = event.get("message", {})

            if "quick_reply" in message:
                payload = message["quick_reply"].get(
                    "payload", ""
                )
                handle_choice(sender, payload)
                continue

            text = message.get("text", "")

            if text:
                handle_text(sender, text)

    return "EVENT_RECEIVED", 200


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", 10000))
    )


import os
import hmac
import hashlib
import logging
import random
import re
import requests

from flask import Flask, request

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

# إعدادات Meta من Environment Variables في Render
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "")
PAGE_ACCESS_TOKEN = os.getenv("PAGE_ACCESS_TOKEN", "")
APP_SECRET = os.getenv("APP_SECRET", "")
GRAPH_VERSION = os.getenv("GRAPH_API_VERSION", "v23.0")

# روابط الصفحات
PAGE1 = "https://www.facebook.com/profile.php?id=61586856437485"
PAGE2 = "https://www.facebook.com/profile.php?id=61583552454935"
DEVELOPER = "https://www.facebook.com/profile.php?id=61593691683164"

# حالة المستخدمين
users = {}

logging.info("Messenger bot starting...")


def send_message(user_id, message):
    """إرسال رسالة نصية مع إظهار خطأ Meta الحقيقي."""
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

    except requests.RequestException as error:
        logging.exception("SEND MESSAGE ERROR: %s", error)
        return False


def send_buttons(user_id, text, buttons):
    """إرسال أزرار Messenger."""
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
        "message": {
            "attachment": {
                "type": "template",
                "payload": {
                    "template_type": "button",
                    "text": text[:640],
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

        logging.info("META BUTTON STATUS: %s", response.status_code)

        if not response.ok:
            logging.error("META BUTTON RESPONSE: %s", response.text)
            return False

        return True

    except requests.RequestException as error:
        logging.exception("BUTTON ERROR: %s", error)
        return False


def send_quick_replies(user_id, text, choices):
    """إرسال قائمة اختيارات."""
    replies = []

    for title, payload in choices[:13]:
        replies.append({
            "content_type": "text",
            "title": title[:20],
            "payload": payload
        })

    if not PAGE_ACCESS_TOKEN:
        logging.error("PAGE_ACCESS_TOKEN is missing")
        return False

    url = f"https://graph.facebook.com/{GRAPH_VERSION}/me/messages"

    headers = {
        "Authorization": f"Bearer {PAGE_ACCESS_TOKEN}",
        "Content-Type": "application/json"
    }

    data = {
        "recipient": {"id": user_id},
        "message": {
            "text": text,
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

        logging.info("META QUICK STATUS: %s", response.status_code)

        if not response.ok:
            logging.error("META QUICK RESPONSE: %s", response.text)
            return False

        return True

    except requests.RequestException as error:
        logging.exception("QUICK REPLY ERROR: %s", error)
        return False


def start(user_id):
    users[user_id] = "page1"

    welcome = [
        "مرحبا بك 👋 أهلاً وسهلاً!",
        "أهلاً بك في بوت عروض الإنترنت 📱",
        "مرحباً! تابع الخطوات للاستفادة من المعلومات والعروض 🎁"
    ]

    send_message(user_id, random.choice(welcome))

    send_buttons(
        user_id,
        "المرحلة الأولى: افتح الصفحة الأولى، ثم اضغط أنهيت.",
        [
            {
                "type": "web_url",
                "url": PAGE1,
                "title": "متابعة الصفحة الأولى"
            },
            {
                "type": "postback",
                "title": "أنهيت",
                "payload": "PAGE1_DONE"
            }
        ]
    )


def second_page(user_id):
    users[user_id] = "page2"

    send_buttons(
        user_id,
        "المرحلة الثانية: افتح الصفحة الثانية، ثم اضغط أنهيت.",
        [
            {
                "type": "web_url",
                "url": PAGE2,
                "title": "متابعة الصفحة الثانية"
            },
            {
                "type": "postback",
                "title": "أنهيت",
                "payload": "PAGE2_DONE"
            }
        ]
    )


def ask_phone(user_id):
    users[user_id] = "phone"

    send_message(
        user_id,
        "أدخل رقم هاتفك 📱\n"
        "يجب أن يتكون من 10 أرقام ويبدأ بـ 05 أو 07.\n"
        "لا ترسل أي رمز تحقق SMS أو كلمة مرور."
    )


def main_menu(user_id):
    number = users.get(user_id + "_number", "")

    if number.startswith("07"):
        show_djezzy(user_id)
    elif number.startswith("05"):
        show_ooredoo(user_id)
    else:
        ask_phone(user_id)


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


def support(user_id):
    users[user_id] = "support"

    send_quick_replies(
        user_id,
        "مركز المساعدة والدعم 🛠️",
        [
            ("المساعدة", "HELP"),
            ("الإبلاغ عن مشكلة", "REPORT"),
            ("التواصل مع المطور", "DEVELOPER"),
            ("العودة للقائمة", "HOME")
        ]
    )


def help_user(user_id):
    send_message(
        user_id,
        "للمساعدة:\n"
        "1- اختر الخدمة المناسبة.\n"
        "2- اتبع التعليمات الظاهرة.\n"
        "3- لا تشارك رمز OTP أو كلمة مرور مع أي شخص."
    )


def report_problem(user_id):
    users[user_id] = "report"

    send_message(
        user_id,
        "اكتب وصف المشكلة في رسالة واحدة، "
        "ولا تضع فيها كلمة مرور أو رمز تحقق."
    )


def service_info(user_id, service):
    messages = {
        "D_2G": "خدمة 2G: لا يمكن للبوت تفعيلها مباشرة. تحقق من شروط جيزي عبر القنوات الرسمية.",
        "D_BALANCE": "لمعرفة رصيدك، استخدم تطبيق جيزي أو رمز الخدمة الرسمي.",
        "D_OFFERS": "للاطلاع على عروض الإنترنت الحالية، تحقق من تطبيق جيزي الرسمي.",
        "D_INVITE": "خدمة الدعوات غير متاحة للتنفيذ الآلي من هذا البوت.",
        "D_CHECK": "لا يمكن للبوت التحقق من الدعوات بشكل مباشر.",
        "D_FRIDAY": "تحقق من عرض الجمعة وشروطه عبر قنوات جيزي الرسمية.",
        "O_DAILY": "تحقق من الهدايا اليومية عبر تطبيق My Ooredoo.",
        "O_GIFT": "تحقق من العروض والهدايا المتاحة في تطبيق My Ooredoo.",
        "O_SNAP": "تحقق من شروط عرض سناب شات عبر أوريدو.",
        "O_5G": "تحقق من تغطية وشروط 5G عبر الموقع الرسمي لأوريدو."
    }

    send_message(
        user_id,
        messages.get(service, "الخدمة غير متاحة حالياً.")
    )

    send_quick_replies(
        user_id,
        "هل تريد خدمة أخرى؟",
        [
            ("القائمة الرئيسية", "HOME"),
            ("الدعم", "SUPPORT")
        ]
    )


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
        send_buttons(
            user_id,
            "للتواصل مع المطور:",
            [
                {
                    "type": "web_url",
                    "url": DEVELOPER,
                    "title": "حساب المطور"
                }
            ]
        )
        return

    if payload in (
        "D_2G", "D_BALANCE", "D_OFFERS",
        "D_INVITE", "D_CHECK", "D_FRIDAY",
        "O_DAILY", "O_GIFT", "O_SNAP", "O_5G"
    ):
        service_info(user_id, payload)
        return


def handle_text(user_id, message):
    message = message.strip()

    if not message:
        return

    state = users.get(user_id)

    if message.lower() in ("ابدأ", "start", "مرحبا", "القائمة"):
        start(user_id)
        return

    if state == "page1":
        send_message(user_id, "افتح الصفحة الأولى ثم اضغط زر أنهيت.")
        return

    if state == "page2":
        send_message(user_id, "افتح الصفحة الثانية ثم اضغط زر أنهيت.")
        return

    if state == "phone":
        if not re.fullmatch(r"0[57][0-9]{8}", message):
            send_message(
                user_id,
                "الرقم غير صحيح ❌\n"
                "أدخل 10 أرقام تبدأ بـ05 أو 07."
            )
            return

        # لا نخزن رقم الهاتف بشكل دائم
        users[user_id + "_number"] = message

        send_message(user_id, "تم قبول صيغة الرقم بنجاح ✅")

        if message.startswith("07"):
            show_djezzy(user_id)
        else:
            show_ooredoo(user_id)

        return

    if state == "report":
        logging.info("USER REPORT received from sender %s", user_id)
        send_message(
            user_id,
            "تم استلام وصف المشكلة في سجل البوت. شكراً لك."
        )
        support(user_id)
        return

    if state == "menu":
        send_message(user_id, "اختر خدمة من الأزرار الموجودة أسفل الرسالة.")
        return

    start(user_id)


def signature_ok(raw_body):
    if not APP_SECRET:
        logging.error("APP_SECRET is missing")
        return False

    signature = request.headers.get("X-Hub-Signature-256", "")

    if not signature.startswith("sha256="):
        return False

    expected = hmac.new(
        APP_SECRET.encode("utf-8"),
        raw_body,
        hashlib.sha256
    ).hexdigest()

    received = signature.split("=", 1)[1]

    return hmac.compare_digest(expected, received)


@app.route("/", methods=["GET"])
def home():
    return "Messenger Bot is running!", 200


@app.route("/webhook", methods=["GET"])
def verify_webhook():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")

    if mode == "subscribe" and token == VERIFY_TOKEN:
        return challenge or "", 200

    return "Verification failed", 403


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
            sender = event.get("sender", {}).get("id")

            if not sender:
                continue

            # تجاهل الرسائل التي أرسلها البوت نفسه
            if event.get("message", {}).get("is_echo"):
                continue

            if "postback" in event:
                payload = event["postback"].get("payload", "")
                handle_choice(sender, payload)
                continue

            message = event.get("message", {})

            if "quick_reply" in message:
                payload = message["quick_reply"].get("payload", "")
                handle_choice(sender, payload)
                continue

            text = message.get("text", "")

            if text:
                handle_text(sender, text)

    return "EVENT_RECEIVED", 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 10000)))

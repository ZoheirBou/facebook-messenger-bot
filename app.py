
import os
import re
import time
import hmac
import hashlib
import logging
import threading
import requests

from flask import Flask, request

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

PAGE_TOKEN = os.getenv("PAGE_ACCESS_TOKEN", "")
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "")
APP_SECRET = os.getenv("APP_SECRET", "")
GRAPH_VERSION = os.getenv("GRAPH_VERSION", "v23.0")

API = f"https://graph.facebook.com/{GRAPH_VERSION}/me/messages"

PAGE1 = "https://www.facebook.com/profile.php?id=61586856437485"
PAGE2 = "https://www.facebook.com/profile.php?id=61583552454935"
PAGE3 = "https://www.facebook.com/"
DEVELOPER = "https://www.facebook.com/profile.php?id=61593691683164"

users = {}
lock = threading.RLock()


def state(user, stage):
    with lock:
        users.setdefault(user, {})["stage"] = stage


def get_stage(user):
    with lock:
        return users.get(user, {}).get("stage", "start")


def send(user, message):
    if not PAGE_TOKEN:
        logging.error("Missing PAGE_ACCESS_TOKEN")
        return

    try:
        r = requests.post(
            API,
            params={"access_token": PAGE_TOKEN},
            json={
                "recipient": {"id": user},
                "message": {"text": message}
            },
            timeout=15
        )
        r.raise_for_status()
    except requests.RequestException:
        logging.exception("Messenger send error")


def send_buttons(user, message, items):
    if not PAGE_TOKEN:
        return

    try:
        r = requests.post(
            API,
            params={"access_token": PAGE_TOKEN},
            json={
                "recipient": {"id": user},
                "message": {
                    "attachment": {
                        "type": "template",
                        "payload": {
                            "template_type": "button",
                            "text": message,
                            "buttons": items
                        }
                    }
                }
            },
            timeout=15
        )
        r.raise_for_status()
    except requests.RequestException:
        logging.exception("Messenger button error")


def web_button(title, url):
    return {
        "type": "web_url",
        "title": title,
        "url": url
    }


def post_button(title, payload):
    return {
        "type": "postback",
        "title": title,
        "payload": payload
    }


def quick_menu(user, title, options):
    state(user, "menu")
    send(user, title)

    for name, payload in options:
        send(user, name)
        send_quick(user, name, payload)


def send_quick(user, title, payload):
    try:
        requests.post(
            API,
            params={"access_token": PAGE_TOKEN},
            json={
                "recipient": {"id": user},
                "message": {
                    "text": title,
                    "quick_replies": [{
                        "content_type": "text",
                        "title": title,
                        "payload": payload
                    }]
                }
            },
            timeout=15
        ).raise_for_status()
    except requests.RequestException:
        logging.exception("Quick reply error")


def start(user):
    state(user, "first")

    send_buttons(
        user,
        "🎁 مرحباً بك في بوت العروض!\n"
        "يرجى متابعة الصفحتين للمتابعة:",
        [
            web_button("متابعة الصفحة الأولى", PAGE1),
            web_button("متابعة الصفحة الثانية", PAGE2),
            post_button("تم، أنهيت ✅", "FIRST_DONE")
        ]
    )


def second_page(user):
    state(user, "second")

    send_buttons(
        user,
        "📢 بقيت خطوة واحدة!\n"
        "يرجى متابعة الصفحة الإضافية:",
        [
            web_button("متابعة الصفحة الإضافية", PAGE3),
            post_button("تم، أنهيت المتابعة ✅", "SECOND_DONE")
        ]
    )


def ask_phone(user):
    state(user, "phone")
    send(user, "📱 أدخل رقم هاتفك المكون من 10 أرقام.")


def main_menu(user):
    state(user, "main")

    send_buttons(
        user,
        "🎁 القائمة الرئيسية\nاختر الخدمة:",
        [
            post_button("جيزي 🔴", "CHOOSE_DJEZZY"),
            post_button("أوريدو 🔴", "CHOOSE_OOREDOO"),
            post_button("الدعم والمساعدة 🛠️", "SUPPORT")
        ]
    )


def show_djezzy(user):
    state(user, "djezzy")

    quick_menu(user, "🎁 عروض جيزي - اختر الخدمة:", [
        ("تفعيل 2G 🎁", "D_2G"),
        ("كم هو رصيدي 💳", "D_BALANCE"),
        ("عروض إنترنت 🌍", "D_INTERNET"),
        ("إرسال دعوة 👥", "D_INVITE"),
        ("فحص دعوة 🎁", "D_CHECK"),
        ("6G الخاص بيوم الجمعة 🎁", "D_FRIDAY"),
        ("الدعم 🛠️", "SUPPORT"),
        ("الرئيسية 🏠", "HOME")
    ])


def show_ooredoo(user):
    state(user, "ooredoo")

    quick_menu(user, "🎁 عروض أوريدو - اختر الخدمة:", [
        ("هدية يومية 🎁", "O_DAILY"),
        ("هدية إضافية 🎁", "O_EXTRA"),
        ("سناب شات 👻", "O_SNAP"),
        ("تفعيل تقنية 5G 🌍", "O_5G"),
        ("الدعم 🛠️", "SUPPORT"),
        ("الرئيسية 🏠", "HOME")
    ])


def support(user):
    state(user, "support")

    send_buttons(
        user,
        "🛠️ مركز المساعدة والدعم\n"
        "اختر ما تريد:",
        [
            post_button("المساعدة ❓", "HELP"),
            post_button("الإبلاغ عن مشكلة ⚠️", "REPORT"),
            web_button("التواصل مع المطور 📩", DEVELOPER),
        ]
    )

    send_quick(user, "العودة للقائمة الرئيسية 🏠", "HOME")


def help_user(user):
    state(user, "support")
    send(
        user,
        "❓ طريقة استخدام البوت:\n\n"
        "1- أكمل خطوات البداية.\n"
        "2- أدخل رقم هاتف صحيح من 10 أرقام.\n"
        "3- اختر شركة الاتصالات.\n"
        "4- اختر العرض الذي تريده.\n\n"
        "لا ترسل كلمات المرور أو رموز التحقق لأي شخص."
    )
    send_quick(user, "العودة للقائمة الرئيسية 🏠", "HOME")


def report_problem(user):
    state(user, "report")
    send(
        user,
        "⚠️ الإبلاغ عن مشكلة\n"
        "اكتب وصف المشكلة التي واجهتك."
    )


def delayed_error(user, is_2g):
    time.sleep(10)

    if is_2g:
        send(
            user,
            "تعذّر تفعيل عرض 2 جيغا ❌\n\n"
            "الشرط: تفعيل عرض إنترنت بقيمة 100 دج أو أكثر، "
            "مرة واحدة على الأقل خلال الشهر الجاري.\n\n"
            "بعد استيفاء الشرط، أعد المحاولة من القائمة."
        )
    else:
        send(
            user,
            "حدث خطأ ❗\n"
            "السيرفر غير متاح في الوقت الحالي 📶\n"
            "يرجى التواصل مع المطور إذا استمرت المشكلة."
        )

    send_quick(user, "القائمة الرئيسية 🏠", "HOME")


def handle_choice(user, code):
    if code == "FIRST_DONE":
        second_page(user)
        return

    if code == "SECOND_DONE":
        ask_phone(user)
        return

    if code == "HOME":
        main_menu(user)
        return

    if code == "SUPPORT":
        support(user)
        return

    if code == "HELP":
        help_user(user)
        return

    if code == "REPORT":
        report_problem(user)
        return

    if code == "CHOOSE_DJEZZY":
        show_djezzy(user)
        return

    if code == "CHOOSE_OOREDOO":
        show_ooredoo(user)
        return

    valid = {
        "D_2G", "D_BALANCE", "D_INTERNET",
        "D_INVITE", "D_CHECK", "D_FRIDAY",
        "O_DAILY", "O_EXTRA", "O_SNAP", "O_5G"
    }

    if code in valid:
        send(
            user,
            "تم تسجيل طلبك بنجاح ✅\n"
            "لا نطلب منك رمز تحقق SMS."
        )

        threading.Thread(
            target=delayed_error,
            args=(user, code == "D_2G"),
            daemon=True
        ).start()


def handle_text(user, text):
    stage = get_stage(user)

    if stage == "phone":
        number = text.strip()

        if not re.fullmatch(r"(05|07)[0-9]{8}", number):
            send(user, "❌ أدخل رقماً صحيحاً من 10 أرقام يبدأ بـ 05 أو 07.")
            return

        if number.startswith("07"):
            show_djezzy(user)
        else:
            show_ooredoo(user)

    elif stage == "report":
        send(
            user,
            "✅ تم استلام وصف المشكلة في المحادثة.\n"
            "يمكنك التواصل مع المطور للإبلاغ عنها:"
        )
        send_buttons(
            user,
            "📩 حساب المطور:",
            [web_button("التواصل مع المطور", DEVELOPER)]
        )
        state(user, "support")

    else:
        start(user)


def valid_signature(body, signature):
    if not APP_SECRET:
        return True

    if not signature or not signature.startswith("sha256="):
        return False

    expected = hmac.new(
        APP_SECRET.encode(),
        body,
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(expected, signature[7:])


@app.route("/", methods=["GET"])
def home():
    return "Messenger Bot V2 is running!"


@app.route("/webhook", methods=["GET"])
def verify():
    if (
        request.args.get("hub.mode") == "subscribe"
        and request.args.get("hub.verify_token") == VERIFY_TOKEN
    ):
        return request.args.get("hub.challenge", ""), 200

    return "Verification failed", 403


@app.route("/webhook", methods=["POST"])
def webhook():
    if not valid_signature(
        request.get_data(),
        request.headers.get("X-Hub-Signature-256")
    ):
        return "Invalid signature", 403

    data = request.get_json(silent=True) or {}

    if data.get("object") != "page":
        return "Not a page event", 404

    for entry in data.get("entry", []):
        for event in entry.get("messaging", []):
            user = event.get("sender", {}).get("id")

            if not user:
                continue

            if event.get("message", {}).get("is_echo"):
                continue

            postback = event.get("postback", {})
            if postback.get("payload"):
                handle_choice(user, postback["payload"])
                continue

            message = event.get("message", {})
            quick = message.get("quick_reply", {})

            if quick.get("payload"):
                handle_choice(user, quick["payload"])
                continue

            text = message.get("text", "")

            if text:
                handle_text(user, text)

    return "EVENT_RECEIVED", 200


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", 5000))
    )

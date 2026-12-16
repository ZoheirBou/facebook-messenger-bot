
import os
import re
import time
import hmac
import hashlib
import random
import logging
import threading
import requests

from flask import Flask, request

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

# إعدادات Meta من Render Environment
TOKEN = os.getenv("PAGE_ACCESS_TOKEN", "")
VERIFY = os.getenv("VERIFY_TOKEN", "")
SECRET = os.getenv("APP_SECRET", "")
VERSION = os.getenv("GRAPH_VERSION", "v23.0")

API = f"https://graph.facebook.com/{VERSION}/me/messages"

# روابط الصفحات
PAGE1 = "https://www.facebook.com/profile.php?id=61586856437485"
PAGE2 = "https://www.facebook.com/profile.php?id=61583552454935"

# ضع رابط الصفحة الثالثة هنا
PAGE3 = "https://www.facebook.com/"

# حساب المطور
DEVELOPER = "https://www.facebook.com/profile.php?id=61593691683164"

users = {}
lock = threading.RLock()


# =================================
# إرسال رسالة
# =================================

def send(user, message):
    if not TOKEN:
        logging.error("PAGE_ACCESS_TOKEN is missing")
        return

    try:
        response = requests.post(
            API,
            params={"access_token": TOKEN},
            json={
                "recipient": {"id": user},
                "message": {"text": message}
            },
            timeout=20
        )

        if not response.ok:
            logging.error(
                "META MESSAGE ERROR: %s - %s",
                response.status_code,
                response.text
            )

    except requests.RequestException as error:
        logging.error("Send error: %s", str(error))


# =================================
# إرسال أزرار
# =================================

def send_buttons(user, message, buttons):
    if not TOKEN:
        logging.error("PAGE_ACCESS_TOKEN is missing")
        return

    try:
        response = requests.post(
            API,
            params={"access_token": TOKEN},
            json={
                "recipient": {"id": user},
                "message": {
                    "attachment": {
                        "type": "template",
                        "payload": {
                            "template_type": "button",
                            "text": message,
                            "buttons": buttons
                        }
                    }
                }
            },
            timeout=20
        )

        if not response.ok:
            logging.error(
                "META BUTTON ERROR: %s - %s",
                response.status_code,
                response.text
            )

    except requests.RequestException as error:
        logging.error("Button error: %s", str(error))


# =================================
# إنشاء الأزرار
# =================================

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


# =================================
# خيارات سريعة في رسالة واحدة
# =================================

def send_quick_replies(user, message, options):
    if not TOKEN:
        logging.error("PAGE_ACCESS_TOKEN is missing")
        return

    replies = [
        {
            "content_type": "text",
            "title": title,
            "payload": payload
        }
        for title, payload in options
    ]

    try:
        response = requests.post(
            API,
            params={"access_token": TOKEN},
            json={
                "recipient": {"id": user},
                "message": {
                    "text": message,
                    "quick_replies": replies
                }
            },
            timeout=20
        )

        if not response.ok:
            logging.error(
                "META QUICK REPLY ERROR: %s - %s",
                response.status_code,
                response.text
            )

    except requests.RequestException as error:
        logging.error("Quick reply error: %s", str(error))


# =================================
# حالة المستخدم
# =================================

def set_stage(user, value):
    with lock:
        users.setdefault(user, {})["stage"] = value


def get_stage(user):
    with lock:
        return users.get(user, {}).get("stage", "start")


# =================================
# رسائل عشوائية
# =================================

def random_welcome(user):
    messages = [
        "🎁 أهلاً بك! يسعدنا وجودك معنا.",
        "🔥 مرحباً! اكتشف الخدمات والعروض المتاحة.",
        "📱 وصلتنا رسالتك، شكراً لتواصلك معنا.",
        "🌍 أهلاً وسهلاً بك في بوت العروض.",
        "🎉 مرحباً بك! لنبدأ رحلتنا الآن.",
        "💙 شكراً لرسالتك، نتمنى لك تجربة ممتعة.",
        "🚀 أهلاً بك! اتبع الخطوات للاستمرار."
    ]

    send(user, random.choice(messages))


# =================================
# بداية البوت
# =================================

def start(user):
    set_stage(user, "first")

    send_buttons(
        user,
        "🎁 تابع الصفحتين للمتابعة:",
        [
            web_button("الصفحة الأولى", PAGE1),
            web_button("الصفحة الثانية", PAGE2),
            post_button("أنهيت ✅", "FIRST_DONE")
        ]
    )


# =================================
# الصفحة الثالثة
# =================================

def second_page(user):
    set_stage(user, "second")

    send_buttons(
        user,
        "📢 بقيت خطوة واحدة، تابع الصفحة:",
        [
            web_button("متابعة الصفحة", PAGE3),
            post_button("أنهيت ✅", "SECOND_DONE")
        ]
    )


# =================================
# طلب رقم الهاتف
# =================================

def ask_phone(user):
    set_stage(user, "phone")
    send(user, "📱 أدخل رقم هاتفك المكون من 10 أرقام.")


# =================================
# القائمة الرئيسية
# =================================

def main_menu(user):
    set_stage(user, "main")

    send_buttons(
        user,
        "🎁 اختر شركة الاتصالات:",
        [
            post_button("جيزي 🔴", "CHOOSE_DJEZZY"),
            post_button("أوريدو 🔴", "CHOOSE_OOREDOO"),
            post_button("الدعم 🛠️", "SUPPORT")
        ]
    )


# =================================
# قائمة جيزي
# =================================

def show_djezzy(user):
    set_stage(user, "djezzy")

    send_quick_replies(
        user,
        "🎁 عروض جيزي - اختر الخدمة:",
        [
            ("تفعيل 2G 🎁", "D_2G"),
            ("رصيدي 💳", "D_BALANCE"),
            ("عروض الإنترنت 🌍", "D_INTERNET"),
            ("إرسال دعوة 👥", "D_INVITE"),
            ("فحص دعوة 🎁", "D_CHECK"),
            ("6G الجمعة 🎁", "D_FRIDAY"),
            ("الدعم 🛠️", "SUPPORT"),
            ("الرئيسية 🏠", "HOME")
        ]
    )


# =================================
# قائمة أوريدو
# =================================

def show_ooredoo(user):
    set_stage(user, "ooredoo")

    send_quick_replies(
        user,
        "🎁 عروض أوريدو - اختر الخدمة:",
        [
            ("هدية يومية 🎁", "O_DAILY"),
            ("هدية إضافية 🎁", "O_EXTRA"),
            ("سناب شات 👻", "O_SNAP"),
            ("تقنية 5G 🌍", "O_5G"),
            ("الدعم 🛠️", "SUPPORT"),
            ("الرئيسية 🏠", "HOME")
        ]
    )


# =================================
# الدعم والمساعدة
# =================================

def support(user):
    set_stage(user, "support")

    send_buttons(
        user,
        "🛠️ مركز المساعدة والدعم:",
        [
            post_button("المساعدة ❓", "HELP"),
            post_button("إبلاغ ⚠️", "REPORT"),
            web_button("المطور 📩", DEVELOPER)
        ]
    )

    send_quick_replies(
        user,
        "للعودة إلى القائمة الرئيسية:",
        [("الرئيسية 🏠", "HOME")]
    )


def help_user(user):
    set_stage(user, "support")

    send(user,
         "❓ طريقة استخدام البوت:\n\n"
         "1- أكمل خطوات البداية.\n"
         "2- أدخل رقم هاتف صحيح.\n"
         "3- اختر شركة الاتصالات.\n"
         "4- اختر الخدمة المطلوبة.\n\n"
         "⚠️ لا ترسل كلمات المرور أو رموز SMS.")

    send_quick_replies(
        user,
        "العودة:",
        [("الرئيسية 🏠", "HOME")]
    )


def report_problem(user):
    set_stage(user, "report")
    send(user, "⚠️ اكتب وصف المشكلة التي واجهتك.")


# =================================
# ردود الخدمات
# =================================

def delayed_response(user, is_2g):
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

    send_quick_replies(
        user,
        "يمكنك العودة للقائمة:",
        [("الرئيسية 🏠", "HOME")]
    )


# =================================
# معالجة الأزرار
# =================================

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

    services = [
        "D_2G",
        "D_BALANCE",
        "D_INTERNET",
        "D_INVITE",
        "D_CHECK",
        "D_FRIDAY",
        "O_DAILY",
        "O_EXTRA",
        "O_SNAP",
        "O_5G"
    ]

    if code in services:
        send(user, "تم استلام طلبك ✅")

        threading.Thread(
            target=delayed_response,
            args=(user, code == "D_2G"),
            daemon=True
        ).start()


# =================================
# معالجة أي رسالة
# =================================

def handle_text(user, text):

    text = (text or "").strip()
    current = get_stage(user)

    # إدخال رقم الهاتف
    if current == "phone":

        if not re.fullmatch(r"(05|07)[0-9]{8}", text):
            send(
                user,
                "❌ الرقم غير صحيح.\n"
                "أدخل رقم هاتف من 10 أرقام يبدأ بـ 05 أو 07."
            )
            return

        if text.startswith("07"):
            show_djezzy(user)
        else:
            show_ooredoo(user)

        return

    # استقبال البلاغ
    if current == "report":

        logging.warning(
            "Problem report received from sender ID: %s",
            user
        )

        send(
            user,
            "✅ تم استقبال وصف المشكلة داخل البوت.\n"
            "للتواصل مع المطور اضغط على الزر."
        )

        send_buttons(
            user,
            "📩 التواصل مع المطور:",
            [web_button("المطور 📩", DEVELOPER)]
        )

        set_stage(user, "support")
        return

    # أي رسالة عادية: رد عشوائي ثم بدء المهام
    random_welcome(user)
    start(user)


# =================================
# التحقق من توقيع Meta
# =================================

def signature_ok(body, signature):

    if not SECRET:
        logging.error("APP_SECRET is missing")
        return False

    if not signature or not signature.startswith("sha256="):
        return False

    expected = hmac.new(
        SECRET.encode(),
        body,
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(expected, signature[7:])


# =================================
# الصفحة الرئيسية
# =================================

@app.route("/", methods=["GET"])
def home():
    return "Messenger Bot is running!"


# =================================
# Webhook verification
# =================================

@app.route("/webhook", methods=["GET"])
def verify():

    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")

    if mode == "subscribe" and token == VERIFY:
        return challenge or "", 200

    return "Verification failed", 403


# =================================
# استقبال رسائل Facebook
# =================================

@app.route("/webhook", methods=["POST"])
def webhook():

    body = request.get_data()

    if not signature_ok(
        body,
        request.headers.get("X-Hub-Signature-256")
    ):
        logging.error("Invalid Meta signature")
        return "Invalid signature", 403

    data = request.get_json(silent=True) or {}

    if data.get("object") != "page":
        return "Not a page event", 404

    for entry in data.get("entry", []):

        for event in entry.get("messaging", []):

            user = event.get("sender", {}).get("id")

            if not user:
                continue

            message = event.get("message", {})

            if message.get("is_echo"):
                continue

            # ضغط زر
            postback = event.get("postback", {})

            if postback.get("payload"):
                handle_choice(user, postback["payload"])
                continue

            # اختيار رد سريع
            quick_reply = message.get("quick_reply", {})

            if quick_reply.get("payload"):
                handle_choice(user, quick_reply["payload"])
                continue

            # أي رسالة نصية أو مرفق
            text = message.get("text", "")

            if text or message.get("attachments"):
                handle_text(user, text or "رسالة جديدة")

    return "EVENT_RECEIVED", 200


# =================================
# تشغيل التطبيق
# =================================

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", 5000))
    )

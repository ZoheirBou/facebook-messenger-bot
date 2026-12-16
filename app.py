import os
import re
import logging
from urllib.parse import urlencode

import requests
from flask import Flask, request

# ===================== الإعدادات =====================
PAGE_ACCESS_TOKEN = os.getenv("PAGE_ACCESS_TOKEN", "ضع_توكن_الصفحة_هنا")
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "my_verify_token")

CLIENT_ID = os.getenv("DJEZZY_CLIENT_ID", "87pIExRhxBb3_wGsA5eSEfyATloa")
CLIENT_SECRET = os.getenv("DJEZZY_CLIENT_SECRET", "uf82p68Bgisp8Yg1Uz8Pf6_v1XYa")
PACKAGE_CODE = "GIFTWALKWIN6GDAY"
BASE_URL = "https://apim.djezzy.dz/mobile-api"
GRAPH_URL = "https://graph.facebook.com/v19.0/me/messages"

logging.basicConfig(level=logging.INFO)
app = Flask(__name__)

# حالة كل مستخدم أثناء عملية التفعيل
users = {}


# ===================== دوال Djezzy =====================
def normalize_phone(value):
    number = re.sub(r"[\s().-]", "", value.strip())
    if number.startswith("+213"):
        number = number[4:]
    elif number.startswith("213"):
        number = number[3:]
    if number.startswith("0"):
        number = number[1:]
    if not re.fullmatch(r"[5-7]\d{8}", number):
        raise ValueError("أرسل رقم جيزي صحيحاً، مثال: 0777470445")
    return "213" + number


def error_message(response):
    try:
        data = response.json()
        return data.get("error_description") or data.get("message")
    except Exception:
        return None


def api_request(method, url, **kwargs):
    response = requests.request(method, url, timeout=30, **kwargs)
    if not response.ok:
        raise RuntimeError(error_message(response) or f"خطأ من الخادم: {response.status_code}")
    return response


def send_otp(phone):
    query = urlencode({"msisdn": phone, "client_id": CLIENT_ID, "scope": "smsotp"})
    api_request(
        "POST",
        f"{BASE_URL}/oauth2/registration?{query}",
        json={
            "consent-agreement": [{"marketing-notifications": False}],
            "is-consent": True,
        },
        headers={"Content-Type": "application/json", "User-Agent": "MobileApp/3.0.9"},
    )


def verify_otp(phone, otp):
    data = urlencode({
        "otp": otp,
        "mobileNumber": phone,
        "scope": "djezzyAppV2",
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "grant_type": "mobile",
    })
    response = api_request(
        "POST",
        f"{BASE_URL}/oauth2/token",
        data=data,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "Dalvik/2.1.0 (Linux; Android 11)",
        },
    )
    token = response.json().get("access_token")
    if not token:
        raise RuntimeError("لم يتم استلام رمز الدخول من Djezzy")
    return token


def activate(phone, token):
    response = requests.post(
        f"{BASE_URL}/services/walk/activate-reward/{phone}",
        json={"packageCode": PACKAGE_CODE},
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "MobileApp/3.0.9",
        },
        timeout=30,
    )
    if response.status_code == 403:
        raise RuntimeError("العرض غير متاح أو تم استعماله مسبقاً")
    if not response.ok:
        raise RuntimeError(error_message(response) or f"فشل التفعيل: {response.status_code}")


# ===================== دوال ماسنجر =====================
def send_message(psid, text, buttons=None):
    """إرسال رسالة؛ buttons قائمة نصوص تظهر كأزرار سريعة."""
    message = {"text": text}
    if buttons:
        message["quick_replies"] = [
            {"content_type": "text", "title": b, "payload": b} for b in buttons
        ]
    r = requests.post(
        GRAPH_URL,
        params={"access_token": PAGE_ACCESS_TOKEN},
        json={"recipient": {"id": psid}, "message": message, "messaging_type": "RESPONSE"},
        timeout=30,
    )
    if not r.ok:
        logging.warning("Messenger send error: %s", r.text)


def handle_message(psid, text):
    text = text.strip()

    if text in ("إلغاء", "CANCEL"):
        users.pop(psid, None)
        send_message(psid, "تم إلغاء العملية.", ["ابدأ"])
        return

    if text in ("ابدأ", "start", "/start", "Get Started", "GET_STARTED"):
        users[psid] = {"step": "phone"}
        send_message(psid, "أهلاً بك في تفعيل عرض Djezzy.\nأرسل رقم جيزي للبدء:", ["إلغاء"])
        return

    state = users.get(psid)
    if not state:
        send_message(psid, "اضغط «ابدأ» للبدء.", ["ابدأ"])
        return

    try:
        if state["step"] == "phone":
            phone = normalize_phone(text)
            state["phone"] = phone
            send_otp(phone)
            state["step"] = "otp"
            send_message(psid, "📩 تم إرسال رمز SMS. أرسل رمز OTP الذي وصلك.", ["إلغاء"])

        elif state["step"] == "otp":
            if not re.fullmatch(r"\d{4,8}", text):
                send_message(psid, "رمز OTP يجب أن يتكون من 4 إلى 8 أرقام.", ["إلغاء"])
                return
            state["token"] = verify_otp(state["phone"], text)
            state["step"] = "confirm"
            send_message(psid, "✅ تم التحقق. اضغط «تفعيل العرض» للمتابعة.", ["تفعيل العرض", "إلغاء"])

        elif state["step"] == "confirm" and text == "تفعيل العرض":
            activate(state["phone"], state["token"])
            users.pop(psid, None)
            send_message(psid, "🎉 تم تفعيل العرض بنجاح!", ["ابدأ"])

        else:
            send_message(psid, "اتبع الأزرار الظاهرة أو اضغط «ابدأ».", ["ابدأ"])

    except Exception as exc:
        logging.exception("Activation error")
        send_message(psid, f"❌ {exc}", ["ابدأ"])


# ===================== Webhook =====================
@app.route("/webhook", methods=["GET"])
def verify():
    if (request.args.get("hub.mode") == "subscribe"
            and request.args.get("hub.verify_token") == VERIFY_TOKEN):
        return request.args.get("hub.challenge", ""), 200
    return "Forbidden", 403


@app.route("/webhook", methods=["POST"])
def webhook():
    data = request.get_json(silent=True) or {}
    if data.get("object") != "page":
        return "ignored", 200

    for entry in data.get("entry", []):
        for event in entry.get("messaging", []):
            psid = event.get("sender", {}).get("id")
            if not psid:
                continue
            if "postback" in event:
                handle_message(psid, event["postback"].get("payload", ""))
            elif "message" in event and not event["message"].get("is_echo"):
                msg = event["message"]
                text = msg.get("quick_reply", {}).get("payload") or msg.get("text")
                if text:
                    handle_message(psid, text)
    return "ok", 200


if __name__ == "__main__":
    if PAGE_ACCESS_TOKEN == "ضع_توكن_الصفحة_هنا":
        raise SystemExit("ضع PAGE_ACCESS_TOKEN أولاً.")
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)))

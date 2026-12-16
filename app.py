"""
Facebook Messenger bot for a Djezzy Page.

This replaces the Telegram transport with Meta Messenger webhooks and buttons.
It deliberately does NOT collect SMS OTPs or Djezzy access tokens in Messenger.
Users must authenticate through an official Djezzy page/app. Configure the
official activation URL below; do not point it to a page that imitates Djezzy.

Install:
    pip install flask requests

Run:
    export PAGE_ACCESS_TOKEN="..."
    export VERIFY_TOKEN="a-long-random-string"
    export META_APP_SECRET="..."
    export DJEZZY_OFFICIAL_URL="https://..."
    python facebook_djezzy_bot.py

Expose this app over HTTPS and set the Facebook webhook callback URL to:
    https://YOUR-DOMAIN/webhook

Subscribe the Page to the "messages", "messaging_postbacks" and
"messaging_optins" webhook fields in Meta for Developers.
"""

import os
import hmac
import hashlib
import logging
import time
from urllib.parse import urlparse

import requests
from flask import Flask, request, abort, jsonify

# -------------------- Configuration --------------------

PAGE_ACCESS_TOKEN = os.getenv("PAGE_ACCESS_TOKEN", "")
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "")
META_APP_SECRET = os.getenv("META_APP_SECRET", "")
GRAPH_API_VERSION = os.getenv("GRAPH_API_VERSION", "v23.0")

# Set this to a genuine Djezzy-owned/official destination.
DJEZZY_OFFICIAL_URL = os.getenv("DJEZZY_OFFICIAL_URL", "")

# Optional: your Facebook personal/page-scoped ID for admin notifications.
ADMIN_PSID = os.getenv("ADMIN_PSID", "")

# Optional shared secret for a trusted activation backend to notify this bot.
ACTIVATION_CALLBACK_SECRET = os.getenv("ACTIVATION_CALLBACK_SECRET", "")

GRAPH_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}/me/messages"
app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("djezzy-messenger")

# Temporary conversation state. Use Redis/database for production and
# multiple server workers; this in-memory dictionary resets on restart.
users = {}
RESEND_COOLDOWN_SECONDS = 60


# -------------------- Meta Messenger helpers --------------------

def verify_signature(raw_body, signature):
    """Validate X-Hub-Signature-256 when an App Secret is configured."""
    if not META_APP_SECRET:
        return True  # Set META_APP_SECRET in production.
    if not signature or not signature.startswith("sha256="):
        return False
    expected = hmac.new(
        META_APP_SECRET.encode("utf-8"), raw_body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature.split("=", 1)[1])


def send_payload(psid, payload):
    if not PAGE_ACCESS_TOKEN:
        log.error("PAGE_ACCESS_TOKEN is missing.")
        return False

    body = {"recipient": {"id": str(psid)}, "messaging_type": "RESPONSE"}
    body.update(payload)

    try:
        response = requests.post(
            GRAPH_URL,
            params={"access_token": PAGE_ACCESS_TOKEN},
            json=body,
            timeout=20,
        )
        if not response.ok:
            log.error("Messenger API error %s: %s",
                      response.status_code, response.text[:500])
            return False
        return True
    except requests.RequestException:
        log.exception("Could not reach Messenger API")
        return False


def send_text(psid, text):
    return send_payload(psid, {"message": {"text": text}})


def send_buttons(psid, text, buttons):
    """Send up to three Messenger template buttons."""
    return send_payload(psid, {
        "message": {
            "attachment": {
                "type": "template",
                "payload": {
                    "template_type": "button",
                    "text": text[:640],
                    "buttons": buttons[:3],
                },
            }
        }
    })


def main_menu(psid):
    buttons = [
        {"type": "postback", "title": "🎁 تفعيل العرض",
         "payload": "ACTIVATE"},
        {"type": "postback", "title": "📋 شرح الخدمة",
         "payload": "HOW_IT_WORKS"},
        {"type": "postback", "title": "🆘 المساعدة",
         "payload": "HELP"},
    ]
    send_buttons(psid, "مرحباً بك في مساعد Djezzy 👋\nاختر الخدمة من الأزرار:", buttons)


def notify_admin(text):
    if ADMIN_PSID:
        send_text(ADMIN_PSID, "🔔 إشعار البوت\n" + text)


def official_url_is_configured():
    if not DJEZZY_OFFICIAL_URL:
        return False
    parsed = urlparse(DJEZZY_OFFICIAL_URL)
    return parsed.scheme == "https" and bool(parsed.netloc)


# -------------------- Conversation actions --------------------

def handle_postback(psid, payload):
    if payload in ("GET_STARTED", "MENU", "BACK_TO_MENU"):
        main_menu(psid)
        return

    if payload == "ACTIVATE":
        users[psid] = {
            "state": "activation_link_sent",
            "last_resend_prompt": time.time(),
        }
        if official_url_is_configured():
            buttons = [{
                "type": "web_url",
                "title": "فتح خدمة Djezzy الرسمية",
                "url": DJEZZY_OFFICIAL_URL,
                "webview_height_ratio": "full",
            }, {
                "type": "postback",
                "title": "📩 إعادة إرسال الرمز",
                "payload": "RESEND_CODE",
            }, {
                "type": "postback",
                "title": "العودة للقائمة",
                "payload": "MENU",
            }]
            send_buttons(
                psid,
                "🔐 أكمل طلب الرمز والتحقق داخل خدمة Djezzy الرسمية. "
                "لإعادة طلب SMS، استخدم زر «إعادة إرسال الرمز» بعد مرور دقيقة. "
                "لن نطلب منك إرسال رمز OTP داخل Messenger.",
                buttons,
            )
        else:
            send_text(
                psid,
                "خدمة التفعيل لم تُربط بعد. على مسؤول الصفحة ضبط "
                "DJEZZY_OFFICIAL_URL إلى رابط رسمي تابع لـ Djezzy. "
                "لا ترسل رقمك أو رمز OTP هنا."
            )
        notify_admin("قام مستخدم بفتح خيار التفعيل في Messenger.")
        return


    if payload == "RESEND_CODE":
        state = users.get(psid)
        if not state or state.get("state") != "activation_link_sent":
            send_text(psid, "ابدأ أولاً من زر «تفعيل العرض».")
            main_menu(psid)
            return

        now = time.time()
        last_prompt = state.get("last_resend_prompt", 0)
        remaining = int(RESEND_COOLDOWN_SECONDS - (now - last_prompt))
        if remaining > 0:
            send_text(
                psid,
                f"⏳ انتظر {remaining} ثانية قبل طلب إعادة إرسال الرمز. "
                "يمكنك إعادة المحاولة بعد انتهاء العد التنازلي."
            )
            return

        state["last_resend_prompt"] = now
        if official_url_is_configured():
            send_buttons(
                psid,
                "📩 يمكنك الآن العودة إلى خدمة Djezzy الرسمية وطلب إرسال رمز جديد. "
                "يُطبّق طلب الإرسال الفعلي داخل خدمة Djezzy.",
                [{
                    "type": "web_url",
                    "title": "إعادة طلب الرمز من Djezzy",
                    "url": DJEZZY_OFFICIAL_URL,
                    "webview_height_ratio": "full",
                }],
            )
        else:
            send_text(psid, "رابط خدمة Djezzy الرسمية غير مضبوط حالياً.")
        return

    if payload == "HOW_IT_WORKS":
        send_buttons(
            psid,
            "طريقة الاستخدام:\n"
            "1) اضغط «تفعيل العرض».\n"
            "2) انتقل إلى خدمة Djezzy الرسمية.\n"
            "3) أكمل التحقق هناك.\n"
            "4) إذا لم يصلك الرمز، استخدم زر إعادة الإرسال بعد 60 ثانية.\n"
            "5) ارجع إلى هذه الصفحة للمساعدة.\n\n"
            "لا تشارك رمز SMS أو كلمة المرور مع أي شخص.",
            [{"type": "postback", "title": "القائمة الرئيسية",
              "payload": "MENU"}],
        )
        return

    if payload == "HELP":
        send_buttons(
            psid,
            "كيف يمكننا مساعدتك؟ اختر أحد الأزرار:",
            [
                {"type": "postback", "title": "طريقة التفعيل",
                 "payload": "HOW_IT_WORKS"},
                {"type": "postback", "title": "بدء التفعيل",
                 "payload": "ACTIVATE"},
                {"type": "postback", "title": "القائمة",
                 "payload": "MENU"},
            ],
        )
        return

    send_text(psid, "لم أفهم الاختيار. استخدم الأزرار للمتابعة.")
    main_menu(psid)


def handle_message(event):
    sender = event.get("sender", {}).get("id")
    if not sender:
        return

    message = event.get("message", {})
    if message.get("is_echo"):
        return

    # Button/template payloads are handled here if delivered as message text.
    quick_payload = message.get("quick_reply", {}).get("payload")
    if quick_payload:
        handle_postback(sender, quick_payload)
        return

    text = (message.get("text") or "").strip().lower()
    if text in ("hi", "hello", "مرحبا", "سلام", "ابدأ", "القائمة", "menu"):
        main_menu(sender)
    elif text in ("إلغاء", "الغاء", "cancel"):
        users.pop(sender, None)
        send_text(sender, "تم إلغاء الخطوة الحالية.")
        main_menu(sender)
    else:
        # The bot is button-first: free text is not used to collect credentials.
        send_text(sender, "للمتابعة دون كتابة، اختر أحد الأزرار أدناه.")
        main_menu(sender)


def process_event(event):
    for item in event.get("messaging", []):
        sender = item.get("sender", {}).get("id")
        if not sender:
            continue

        if item.get("postback"):
            handle_postback(sender, item["postback"].get("payload", ""))
        elif item.get("message"):
            handle_message(item)


# -------------------- Webhook routes --------------------

@app.route("/webhook", methods=["GET"])
def verify_webhook():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge", "")

    if mode == "subscribe" and VERIFY_TOKEN and token == VERIFY_TOKEN:
        return challenge, 200
    return "Verification failed", 403


@app.route("/webhook", methods=["POST"])
def receive_webhook():
    if not verify_signature(request.get_data(), request.headers.get("X-Hub-Signature-256", "")):
        abort(403)

    data = request.get_json(silent=True) or {}
    if data.get("object") != "page":
        return "Not a Page event", 404

    for entry in data.get("entry", []):
        process_event(entry)

    return "EVENT_RECEIVED", 200


@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "ok": True,
        "page_token_configured": bool(PAGE_ACCESS_TOKEN),
        "verify_token_configured": bool(VERIFY_TOKEN),
        "official_activation_url_configured": official_url_is_configured(),
    })


@app.route("/activation-callback", methods=["POST"])
def activation_callback():
    """
    Optional notification endpoint for a separate, trusted Djezzy integration.
    It accepts only a success/failure notification; never send OTPs or tokens.
    Protect it with a long random ACTIVATION_CALLBACK_SECRET.
    """
    if not ACTIVATION_CALLBACK_SECRET:
        abort(404)

    supplied = request.headers.get("X-Callback-Secret", "")
    if not hmac.compare_digest(supplied, ACTIVATION_CALLBACK_SECRET):
        abort(403)

    data = request.get_json(silent=True) or {}
    status = data.get("status")
    psid = str(data.get("psid", ""))

    if status == "success" and psid:
        send_text(psid, "🎉 تم تأكيد نجاح العملية من خدمة التفعيل الرسمية.")
        notify_admin("وصل إشعار نجاح من خدمة التفعيل الرسمية.")
    elif status == "failed" and psid:
        send_text(psid, "تعذر إكمال العملية. يرجى المحاولة عبر Djezzy الرسمية.")
    else:
        return jsonify({"ok": False, "error": "Invalid callback data"}), 400

    return jsonify({"ok": True})


if __name__ == "__main__":
    if not VERIFY_TOKEN:
        raise SystemExit("Set VERIFY_TOKEN before starting the server.")
    # For production, run behind a real HTTPS reverse proxy / WSGI server.
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)

import os
import re
from urllib.parse import urlencode

import requests

# ===================== الإعدادات =====================
CLIENT_ID = os.getenv("DJEZZY_CLIENT_ID", "87pIExRhxBb3_wGsA5eSEfyATloa")
CLIENT_SECRET = os.getenv("DJEZZY_CLIENT_SECRET", "uf82p68Bgisp8Yg1Uz8Pf6_v1XYa")
PACKAGE_CODE = "GIFTWALKWIN6GDAY"
BASE_URL = "https://apim.djezzy.dz/mobile-api"


def normalize_phone(value):
    number = re.sub(r"[\s().-]", "", value.strip())
    if number.startswith("+213"):
        number = number[4:]
    elif number.startswith("213"):
        number = number[3:]
    if number.startswith("0"):
        number = number[1:]
    if not re.fullmatch(r"[5-7]\d{8}", number):
        raise ValueError("أدخل رقم جيزي صحيحاً، مثال: 0777470445")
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


def main():
    try:
        phone = normalize_phone(input("أدخل رقم جيزي: "))
        send_otp(phone)
        print("📩 تم إرسال رمز SMS.")

        otp = input("أدخل رمز OTP: ").strip()
        if not re.fullmatch(r"\d{4,8}", otp):
            print("❌ رمز OTP يجب أن يتكون من 4 إلى 8 أرقام.")
            return

        token = verify_otp(phone, otp)
        print("✅ تم التحقق.")

        if input("اكتب y لتفعيل العرض: ").strip().lower() != "y":
            print("تم الإلغاء.")
            return

        activate(phone, token)
        print("🎉 تم تفعيل العرض بنجاح!")
    except Exception as exc:
        print(f"❌ {exc}")


if __name__ == "__main__":
    main()

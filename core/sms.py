"""ارسال پیامک کد ورود. در توسعه کد در ترمینال چاپ می‌شود؛ در production از کاوه‌نگار استفاده می‌شود."""
import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class SMSError(Exception):
    pass


def send_otp(phone, code):
    backend = settings.SMS_BACKEND
    if backend == "console":
        # حالت توسعه: کد فقط در ترمینال دیده می‌شود. در production اجازه ندارد فعال باشد.
        if not settings.DEBUG:
            raise SMSError("حالت console فقط در توسعه مجاز است")
        print(f"[SMS-TEST] کد ورود برای {phone}: {code}")
        return
    if backend == "kavenegar":
        _send_kavenegar(phone, code)
        return
    raise SMSError(f"سرویس پیامک ناشناخته: {backend}")


def _send_kavenegar(phone, code):
    """ارسال با قالب تأییدشده (Lookup) کاوه‌نگار؛ متن قالب در پنل کاوه‌نگار تعریف می‌شود."""
    if not settings.KAVENEGAR_API_KEY:
        raise SMSError("کلید API کاوه‌نگار تنظیم نشده است")
    url = f"https://api.kavenegar.com/v1/{settings.KAVENEGAR_API_KEY}/verify/lookup.json"
    try:
        response = requests.post(
            url,
            data={"receptor": phone, "token": code, "template": settings.KAVENEGAR_TEMPLATE},
            timeout=10,
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        # خطای شبکه یا سرویس؛ شماره و کد در لاگ ثبت نمی‌شود
        # متن خطای requests شامل آدرس و کلید API است، پس فقط نوع خطا و کد وضعیت ثبت می‌شود
        status = getattr(exc.response, "status_code", None)
        logger.error("ارسال پیامک کاوه‌نگار ناموفق بود: %s (status=%s)", type(exc).__name__, status)
        raise SMSError("ارسال پیامک با خطا مواجه شد، لطفاً دوباره تلاش کنید")


def send_order_update(phone, order_number, status_label):
    """ارسال پیامک تغییر وضعیت سفارش؛ در محیط توسعه فقط لاگ کنسول تولید می‌شود."""
    text = f"وضعیت سفارش {order_number}: {status_label}؛ جهیزیه‌سرا"
    if settings.SMS_BACKEND == "console":
        if not settings.DEBUG:
            raise SMSError("حالت console فقط در توسعه مجاز است")
        print(f"[SMS-TEST] پیام وضعیت سفارش برای {phone}: {text}")
        return
    if settings.SMS_BACKEND != "kavenegar" or not settings.KAVENEGAR_API_KEY:
        raise SMSError("سرویس پیامک سفارش تنظیم نشده است")
    try:
        response = requests.post(
            f"https://api.kavenegar.com/v1/{settings.KAVENEGAR_API_KEY}/sms/send.json",
            data={"receptor": phone, "message": text, "sender": settings.KAVENEGAR_SENDER}, timeout=10,
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        logger.error("ارسال پیامک وضعیت سفارش ناموفق بود: %s", type(exc).__name__)
        raise SMSError("ارسال پیامک تغییر وضعیت ناموفق بود")


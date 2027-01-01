"""اتصال به درگاه پرداخت زیبال (API نسخه v1).

مبالغ در سیستم به تومان ذخیره می‌شوند؛ زیبال مبلغ را به ریال می‌گیرد (×۱۰).
برای تست از merchant=zibal استفاده کنید (بدون پول واقعی).
"""
import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

# 100: موفق | 201: قبلاً تأیید شده
SUCCESS_RESULTS = (100, 201)
API_BASE = "https://gateway.zibal.ir/v1"
START_BASE = "https://gateway.zibal.ir/start"


def _merchant():
    """در حالت سندباکس از مرچنت تست زیبال استفاده می‌شود؛ در حالت واقعی مرچنت از .env خوانده می‌شود."""
    if settings.ZIBAL_SANDBOX:
        return "zibal"
    merchant = (settings.ZIBAL_MERCHANT or "").strip()
    if not merchant or merchant == "zibal":
        logger.error("ZIBAL_MERCHANT واقعی تنظیم نشده؛ پرداخت واقعی غیرفعال است. ZIBAL_SANDBOX=0 و کد پذیرنده را در .env بگذارید.")
        return ""
    return merchant


def _to_rial(amount_toman: int) -> int:
    """تبدیل تومان به ریال."""
    return int(amount_toman) * 10


def request_payment(amount, description, callback_url, phone, order_id=None):
    """درخواست پرداخت می‌دهد.

    خروجی: (track_id به‌صورت str, آدرس صفحه پرداخت) یا (None, None).
    """
    merchant = _merchant()
    if not merchant:
        return None, None
    payload = {
        "merchant": merchant,
        "amount": _to_rial(amount),
        "callbackUrl": callback_url,
        "description": (description or "")[:255],
        "mobile": phone or "",
    }
    if order_id:
        payload["orderId"] = str(order_id)

    try:
        resp = requests.post(f"{API_BASE}/request", json=payload, timeout=12)
        data = resp.json() if resp.content else {}
    except (requests.RequestException, ValueError) as exc:
        logger.warning("zibal request failed: %s", exc)
        return None, None

    if data.get("result") == 100 and data.get("trackId"):
        track_id = str(data["trackId"])
        return track_id, f"{START_BASE}/{track_id}"

    logger.warning(
        "zibal request rejected: result=%s message=%s",
        data.get("result"),
        data.get("message"),
    )
    return None, None


def verify_payment(track_id, amount=None):
    """تأیید نهایی پرداخت.

    خروجی: (موفق بودن, شماره مرجع) — در خطای شبکه (None, "").
    amount فقط برای لاگ/سازگاری با رابط قبلی نگه داشته شده است.
    """
    payload = {
        "merchant": _merchant(),
        "trackId": int(track_id) if str(track_id).isdigit() else track_id,
    }
    try:
        resp = requests.post(f"{API_BASE}/verify", json=payload, timeout=12)
        data = resp.json() if resp.content else {}
    except (requests.RequestException, ValueError) as exc:
        logger.warning("zibal verify failed: %s", exc)
        return None, ""  # وضعیت نامشخص: پرداخت نباید ناموفق ثبت شود

    result = data.get("result")
    if result in SUCCESS_RESULTS:
        ref = data.get("refNumber") or data.get("cardNumber") or ""
        return True, str(ref)

    logger.info(
        "zibal verify not successful: result=%s status=%s message=%s",
        result,
        data.get("status"),
        data.get("message"),
    )
    return False, ""

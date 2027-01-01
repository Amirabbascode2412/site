"""رمزنگاری اطلاعات حساس با Fernet و هش HMAC برای جستجو بدون رمزگشایی."""
import hashlib
import hmac
import logging

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings

logger = logging.getLogger(__name__)


def _fernet():
    return Fernet(settings.FIELD_ENCRYPTION_KEY.encode())


def encrypt_text(value):
    """متن ساده را به توکن رمزنگاری‌شده تبدیل می‌کند."""
    if not value:
        return ""
    return _fernet().encrypt(value.encode()).decode()


def decrypt_text(token):
    """توکن را برمی‌گرداند. اگر داده خراب یا کلید اشتباه باشد، لاگ می‌کند و رشته خالی می‌دهد."""
    if not token:
        return ""
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken:
        logger.error("رمزگشایی یک فیلد ناموفق بود؛ کلید یا داده را بررسی کنید")
        return ""


def keyed_hash(value):
    """هش HMAC؛ کلید آن از کلید اصلی مشتق می‌شود تا متغیر محیطی اضافه لازم نباشد."""
    key = hashlib.sha256(settings.FIELD_ENCRYPTION_KEY.encode() + b"|hmac").digest()
    return hmac.new(key, value.encode(), hashlib.sha256).hexdigest()

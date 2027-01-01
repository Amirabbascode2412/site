"""کد دومرحله‌ای زمان‌دار (TOTP، استاندارد RFC 6238) سازگار با Google Authenticator."""
import base64
import hashlib
import hmac
import secrets
import struct
import time

STEP = 30


def new_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode()


def code_at(secret, step):
    digest = hmac.new(base64.b32decode(secret), struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return f"{number % 10**6:06d}"


def matching_step(secret, code, now=None):
    """شماره بازه‌ای که کد با آن جور است (با ۳۰ ثانیه اختلاف ساعت)، وگرنه None."""
    current = int((time.time() if now is None else now) // STEP)
    for step in (current - 1, current, current + 1):
        if hmac.compare_digest(code_at(secret, step).encode(), (code or "").encode()):
            return step
    return None

"""اعتبارسنجی ورودی‌ها: نام و آدرس فارسی، پلاک و کد پستی عددی، شماره موبایل."""
import re

from django.core.exceptions import ValidationError

from .utils import DIGIT_TABLE, normalize_phone

# یکسان‌سازی حروف عربی به فارسی (ي→ی، ك→ک)
_CHAR_FIX = str.maketrans({"ي": "ی", "ك": "ک"})

# حروف فارسی و فاصله و نیم‌فاصله؛ بدون عدد و بدون حروف لاتین
NAME_RE = re.compile(r"^[\u0622-\u06D3\u200c ]+$")
# متن آدرس: حروف فارسی، عدد (فارسی یا انگلیسی)، فاصله، و علائم رایج نگارشی
TEXT_RE = re.compile(r"^[\u0622-\u06D3\u06F0-\u06F9\u0660-\u0669\u200c 0-9\-،.,/()]+$")
PLATE_RE = re.compile(r"^[0-9]{1,5}$")
POSTAL_RE = re.compile(r"^[0-9]{10}$")


def normalize_text(value):
    """فاصله‌های اضافی را حذف، حروف عربی را فارسی و ارقام را انگلیسی می‌کند."""
    value = (value or "").translate(_CHAR_FIX).strip()
    return " ".join(value.split())


def normalize_digits(value):
    return normalize_text(value).translate(DIGIT_TABLE)


def validate_persian_name(value):
    if not NAME_RE.fullmatch(normalize_text(value)):
        raise ValidationError("نام و نام خانوادگی فقط باید با حروف فارسی نوشته شود.")


def validate_persian_text(value):
    if not TEXT_RE.fullmatch(normalize_text(value)):
        raise ValidationError("این فیلد فقط باید با حروف فارسی نوشته شود.")


def validate_plate(value):
    if not PLATE_RE.fullmatch(normalize_digits(value)):
        raise ValidationError("پلاک فقط باید عدد باشد (حداکثر ۵ رقم).")


def validate_postal_code(value):
    if not POSTAL_RE.fullmatch(normalize_digits(value)):
        raise ValidationError("کد پستی باید دقیقاً ۱۰ رقم باشد.")


def validate_phone(value):
    if normalize_phone(value) is None:
        raise ValidationError("شماره موبایل معتبر نیست. مثال: ۰۹۱۲۳۴۵۶۷۸۹")


def validate_otp_code(value):
    if not re.fullmatch(r"[0-9]{6}", normalize_digits(value)):
        raise ValidationError("کد باید ۶ رقم باشد.")

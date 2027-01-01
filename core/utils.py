"""ابزارهای کمکی: نرمال‌سازی شماره موبایل و پاک‌سازی تصویر."""
import re
import uuid
from io import BytesIO

from django.core.files.base import ContentFile
from django.core.exceptions import ValidationError
from PIL import Image, ImageOps, UnidentifiedImageError

# سقف پیکسل: تصویرهای فشرده‌ای که پس از باز شدن حافظه زیادی می‌گیرند رد می‌شوند
Image.MAX_IMAGE_PIXELS = 40_000_000

# تبدیل ارقام فارسی و عربی به انگلیسی
_DIGITS = {}
for _i in range(10):
    _DIGITS[ord(str(_i))] = str(_i)
    _DIGITS[ord("۰") + _i] = str(_i)
    _DIGITS[ord("٠") + _i] = str(_i)
DIGIT_TABLE = str.maketrans(_DIGITS)

MOBILE_RE = re.compile(r"09\d{9}")
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_IMAGE_BYTES = 8 * 1024 * 1024  # سقف فایل ورودی
MAX_SIDE = 1200
MAX_UPLOAD_PIXELS = 50_000_000
TARGET_BYTES = 200 * 1024  # سقف حجم عکس ذخیره‌شده


def normalize_phone(raw):
    """شماره را به شکل 09xxxxxxxxx برمی‌گرداند یا None اگر معتبر نباشد."""
    value = (raw or "").translate(DIGIT_TABLE).replace(" ", "").replace("-", "")
    if value.startswith("+98"):
        value = "0" + value[3:]
    elif value.startswith("98") and len(value) == 12:
        value = "0" + value[2:]
    return value if MOBILE_RE.fullmatch(value) else None


def _open_checked(uploaded):
    if uploaded.size > MAX_IMAGE_BYTES:
        raise ValidationError("حجم تصویر نباید بیشتر از ۸ مگابایت باشد.")
    try:
        probe = Image.open(uploaded)
        probe.verify()
        uploaded.seek(0)
        image = Image.open(uploaded)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError):
        raise ValidationError("فایل انتخابی تصویر معتبر نیست.")
    if image.format not in ALLOWED_IMAGE_FORMATS:
        raise ValidationError("فقط فرمت‌های JPG، PNG و WEBP پذیرفته می‌شوند.")
    if image.width * image.height > MAX_UPLOAD_PIXELS:  # فایل کم‌حجمی که حافظه زیادی می‌گیرد
        raise ValidationError("ابعاد تصویر بیش از حد بزرگ است.")
    return image


def compress_image(image):
    """تصویر را به JPEG با ضلع حداکثر ۱۲۰۰ پیکسل و حجم حداکثر ۲۰۰ کیلوبایت تبدیل می‌کند."""
    image.draft("RGB", (MAX_SIDE, MAX_SIDE))  # عکس‌های بزرگ JPEG با حافظه کمتر باز می‌شوند
    image = ImageOps.exif_transpose(image).convert("RGBA")  # چرخش عکس گوشی
    flat = Image.new("RGB", image.size, "white")  # زمینه شفاف سفید می‌شود، نه سیاه
    flat.paste(image, mask=image.getchannel("A"))
    flat.thumbnail((MAX_SIDE, MAX_SIDE))
    quality = 82
    while True:
        buffer = BytesIO()
        flat.save(buffer, "JPEG", quality=quality, optimize=True, progressive=True)
        if buffer.tell() <= TARGET_BYTES or max(flat.size) <= 400:
            return buffer.getvalue()
        if quality > 60:
            quality -= 8
        else:
            flat.thumbnail((int(flat.width * 0.85), int(flat.height * 0.85)))


def clean_uploaded_image(uploaded):
    """
    تصویر آپلودی را بررسی، دوباره‌سازی و کم‌حجم می‌کند.
    بازسازی با Pillow محتوای مخرب داخل فایل را هم حذف می‌کند.
    """
    if uploaded is None:
        return None
    data = compress_image(_open_checked(uploaded))
    return ContentFile(data, name=f"{uuid.uuid4().hex}.jpg")


def clean_uploaded_icon(uploaded):
    """لوگوی کوچک دسته‌بندی؛ شفافیت حفظ می‌شود."""
    image = ImageOps.exif_transpose(_open_checked(uploaded)).convert("RGBA")
    image.thumbnail((256, 256))
    buffer = BytesIO()
    image.save(buffer, "WEBP", quality=85)
    return ContentFile(buffer.getvalue(), name=f"{uuid.uuid4().hex}.webp")

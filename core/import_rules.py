"""
منطق ورود گروهی کالاها (بدون وابستگی به دیتابیس؛ قابل تست جداگانه).
ورودی: فایل CSV یا XLSX با ستون‌های name, category, price, description, hashtags, in_stock, is_active.
"""
import csv
import io
import zipfile

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill

from .search import extract_hashtags, parse_tag_field
from .validators import normalize_digits, normalize_text

COLUMNS = ["name", "category", "price", "description", "hashtags", "in_stock", "is_active"]
MAX_ROWS = 1000
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 30 * 1024 * 1024  # جلوگیری از فایل‌های فشرده‌ای که بعد از باز شدن حافظه را پر می‌کنند

YES = {"1", "yes", "y", "true", "بله", "دارد", "موجود"}
NO = {"0", "no", "n", "false", "خیر", "ندارد", "ناموجود"}


ALIASES = {
    "name": ("نام", "نام کالا", "کالا", "عنوان", "شرح کالا", "product", "title"),
    "category": ("دسته", "دسته بندی", "دسته‌بندی", "گروه"),
    "price": ("قیمت", "قیمت (تومان)", "قیمت تومان", "مبلغ", "فی"),
    "description": ("توضیحات", "توضیح"),
    "hashtags": ("هشتگ", "هشتگ ها", "هشتگ‌ها", "برچسب"),
    "in_stock": ("موجود", "موجودی"),
    "is_active": ("فعال", "نمایش"),
}
_HEADERS = {alias: key for key, names in ALIASES.items() for alias in (key, *names)}


def _canonical(row):
    """سرستون‌های فارسی یا متفاوت را به نام استاندارد تبدیل می‌کند."""
    result = {}
    for header, value in row.items():
        header = header.strip().lower().replace("ي", "ی").replace("ك", "ک")
        result[_HEADERS.get(header, header)] = value
    result.setdefault("category", "")
    result["category"] = result["category"] or "عمومی"
    return result


def _cell(value):
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).strip()


def parse_csv(data):
    """CSV با کدگذاری UTF-8 (با یا بدون BOM) را به لیست ردیف تبدیل می‌کند."""
    text = data.decode("utf-8-sig")
    return [{k: _cell(v) for k, v in row.items() if k} for row in csv.DictReader(io.StringIO(text, newline=""))]


def _check_xlsx_size(data):
    """xlsx در اصل یک فایل ZIP است؛ قبل از باز کردن، حجم بعد از خارج شدن از فشرده‌سازی را می‌سنجیم."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            total = sum(info.file_size for info in archive.infolist())
    except zipfile.BadZipFile:
        raise ValueError("فایل اکسل معتبر نیست")
    if total > MAX_UNCOMPRESSED_BYTES:
        raise ValueError("محتوای فایل اکسل بیش از حد بزرگ است")


def parse_xlsx(data):
    """اولین شیت فایل اکسل؛ ردیف اول سرستون است."""
    _check_xlsx_size(data)
    workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    sheet = workbook.active
    rows = sheet.iter_rows(values_only=True)
    try:
        header = [_cell(h).lower() for h in next(rows)]
    except StopIteration:
        return []
    result = []
    for values in rows:
        row = {header[i]: _cell(v) for i, v in enumerate(values) if i < len(header) and header[i]}
        if any(row.values()):
            result.append(row)
    workbook.close()
    return result


def to_bool(value, default):
    v = normalize_text(value).lower()
    if not v:
        return default
    if v in YES:
        return True
    if v in NO:
        return False
    raise ValueError(f"مقدار «{value}» برای بله/خیر معتبر نیست")


def validate_rows(rows):
    """
    خروجی: (items, errors)
    items: لیست کالاهای آماده ذخیره (فقط اگر errors خالی باشد معنا دارد)
    errors: لیست پیام‌های خطا برای هر ردیف
    """
    if len(rows) > MAX_ROWS:
        return [], [f"حداکثر {MAX_ROWS} ردیف مجاز است"]
    items, errors, seen = [], [], set()
    for line, row in enumerate(rows, start=2):
        row = _canonical(row)
        try:
            name = normalize_text(row.get("name", ""))
            category = normalize_text(row.get("category", ""))
            if not name or not category:
                raise ValueError("نام کالا و دسته‌بندی الزامی است")
            if len(name) > 200 or len(category) > 200:
                raise ValueError("نام کالا و دسته‌بندی حداکثر ۲۰۰ نویسه است")
            price_raw = normalize_digits(row.get("price", "")).replace(",", "").replace("٫", "")
            if not price_raw.isdigit() or int(price_raw) <= 0:
                raise ValueError("قیمت باید عدد مثبت باشد")
            if int(price_raw) > 2_147_483_647:
                raise ValueError("قیمت بیش از حد بزرگ است")
            description = (row.get("description") or "").strip()
            tags = parse_tag_field(row.get("hashtags", "")) + extract_hashtags(description)
            key = (category, name)
            if key in seen:
                raise ValueError("این کالا در همین فایل تکراری است")
            seen.add(key)
            items.append({
                "_given": [k for k in ("description", "hashtags", "in_stock", "is_active") if row.get(k)],
                "name": name,
                "category": category,
                "price": int(price_raw),
                "description": description,
                "hashtags": " ".join("#" + t.replace(" ", "_") for t in dict.fromkeys(tags))[:300],
                "in_stock": to_bool(row.get("in_stock", ""), True),
                "is_active": to_bool(row.get("is_active", ""), True),
            })
        except ValueError as exc:
            errors.append(f"ردیف {line}: {exc}")
    return ([], errors) if errors else (items, [])


CATALOG = {
    "آشپزخانه": [("سرویس قابلمه ۱۰ پارچه", 6500000, "جنس گرانیت، درب پیرکس"), ("زودپز ۶ لیتر", 2800000, "استیل، سوپاپ اطمینان"),
                 ("سرویس قاشق و چنگال ۱۴۲ پارچه", 4200000, "استیل، ۲۴ نفره"), ("سرویس چینی ۱۰۲ پارچه", 12000000, "۱۸ نفره")],
    "برقی آشپزخانه": [("چای‌ساز برقی", 2500000, "۲۲۰۰ وات، کتری استیل"), ("غذاساز", 5800000, "۱۰۰۰ وات، چندکاره"),
                      ("سرخ‌کن بدون روغن", 6900000, "۵ لیتر، دیجیتال"), ("مایکروویو", 9500000, "۳۰ لیتر، گریل")],
    "لوازم بزرگ": [("یخچال فریزر", 65000000, "۲۸ فوت، نوفراست"), ("ماشین لباسشویی ۸ کیلو", 42000000, "۱۴۰۰ دور"),
                   ("ماشین ظرفشویی ۱۴ نفره", 48000000, "۳ سبد"), ("اجاق گاز ۵ شعله", 18000000, "فردار")],
    "صوتی و تصویری": [("تلویزیون ۵۵ اینچ", 35000000, "4K هوشمند"), ("ساندبار", 7500000, "بلوتوث")],
    "نظافت": [("جاروبرقی", 8500000, "۲۲۰۰ وات، کیسه‌ای"), ("اتو بخار", 2200000, "کف سرامیکی")],
    "خواب و پذیرایی": [("سرویس خواب دو نفره ۶ تکه", 3800000, "پنبه"), ("پتو دو نفره", 2600000, "گلبافت")],
}
HEADERS = ["دسته", "نام", "قیمت", "توضیحات", "هشتگ", "موجود", "نمایش"]


def build_template_xlsx():
    """فایل آماده دسته‌بندی‌شده. «نمایش» خیر است تا قیمت نمونه به‌اشتباه منتشر نشود."""
    book = Workbook()
    sheet = book.active
    sheet.title = "کالاها"
    sheet.sheet_view.rightToLeft = True
    sheet.append(HEADERS)
    for category, products in CATALOG.items():
        for name, price, spec in products:
            sheet.append([category, name, price, spec, "#" + category.replace(" ", "_"), "بله", "خیر"])
    for letter, width in zip("ABCDEFG", (18, 34, 16, 38, 22, 9, 9)):
        sheet.column_dimensions[letter].width = width
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="0B2A6F")
    for row in sheet.iter_rows(min_row=2, min_col=3, max_col=3):
        row[0].number_format = "#,##0"
    sheet.freeze_panes = "A2"
    guide = book.create_sheet("راهنما")
    guide.sheet_view.rightToLeft = True
    guide.column_dimensions["A"].width = 90
    for line in ("قیمت‌ها فقط نمونه‌اند؛ قیمت واقعی خودتان را به تومان بنویسید.",
                 "بعد از اصلاح قیمت، ستون «نمایش» را «بله» کنید تا کالا در سایت و جست‌وجو دیده شود.",
                 "سرستون‌ها را تغییر ندهید. عکس کالا را از پنل اضافه کنید."):
        guide.append([line])
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()

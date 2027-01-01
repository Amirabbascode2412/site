"""
موتور جستجوی فارسی فروشگاه.

ویژگی‌ها:
- نرمال‌سازی: یکسان‌سازی «ی/ي» و «ک/ك»، حذف اعراب و کشیده، ارقام فارسی و عربی، و نیم‌فاصله.
- هشتگ: هشتگ‌های داخل توضیحات (کپشن) کالا و فیلد هشتگ‌ها به‌صورت خودکار خوانده می‌شوند.
- امتیازدهی: تطابق کامل کلمه در نام، هشتگ یا توضیحات امتیاز بیشتری دارد.
- جستجوی چندکلمه‌ای: کالا باید همه کلمه‌های جستجو را داشته باشد؛ در غیر این صورت نتایج «نزدیک» نشان داده می‌شوند.
- پیشنهاد املای نزدیک: اگر چیزی پیدا نشد، کلمه‌های مشابه از واژگان فروشگاه پیشنهاد می‌شوند.

این ماژول عمداً به Django وابسته نیست تا بتوان آن را جداگانه تست کرد.
"""
import difflib
import re

# یکسان‌سازی حروف عربی و شکل‌های مشابه به فارسی
_CHAR_MAP = str.maketrans({"ي": "ی", "ك": "ک", "ة": "ه", "ؤ": "و", "إ": "ا", "أ": "ا", "آ": "ا"})
# ارقام فارسی و عربی به انگلیسی
_DIGIT_MAP = {}
for _i in range(10):
    _DIGIT_MAP[ord("۰") + _i] = str(_i)
    _DIGIT_MAP[ord("٠") + _i] = str(_i)
_DIACRITICS = re.compile("[\u064B-\u065F\u0640]")  # اعراب و کشیده
_PUNCT = re.compile(r"[\u060C\u061B\u061F.,!?:;()\[\]{}\"'«»/\\\-_|+*=<>]+")
# هشتگ: # و سپس کلمه تا فاصله یا علامت نگارشی
_HASHTAG = re.compile(r"#([^\s#\u060C\u061B\u061F.,!?:;()\[\]{}\"'«»/\\]+)")

MAX_TOKENS = 6


def normalize(text):
    """متن را برای مقایسه یکسان می‌کند."""
    text = (text or "").translate(_CHAR_MAP).translate(_DIGIT_MAP)
    text = _DIACRITICS.sub("", text)
    text = text.replace("\u200c", " ").replace("\u200d", " ")  # نیم‌فاصله مثل «فاطمه‌زهرا»
    text = _PUNCT.sub(" ", text)
    return " ".join(text.lower().split())


def extract_hashtags(text):
    """هشتگ‌های یک متن (کپشن) را به شکل نرمال برمی‌گرداند."""
    tags = []
    for raw in _HASHTAG.findall(text or ""):
        tag = normalize(raw)
        if tag and tag not in tags:
            tags.append(tag)
    return tags


def parse_tag_field(value):
    """فیلد دستی هشتگ‌ها را می‌خواند؛ هم با # و هم بدون آن (جدا با ویرگول یا فاصله)."""
    value = value or ""
    if "#" in value:
        return extract_hashtags(value)
    parts = re.split(r"[,\s،]+", value)
    return [normalize(p) for p in parts if normalize(p)]


def tokenize(query):
    """جستجو را به کلمه‌های یکتا تبدیل می‌کند؛ علامت # حذف می‌شود."""
    tokens = normalize((query or "").replace("#", " ")).split()
    unique = list(dict.fromkeys(tokens))
    return unique[:MAX_TOKENS]


def product_tags(product):
    """همه هشتگ‌های یک کالا: فیلد دستی + هشتگ‌های داخل توضیحات."""
    tags = parse_tag_field(getattr(product, "hashtags", ""))
    for tag in extract_hashtags(getattr(product, "description", "")):
        if tag not in tags:
            tags.append(tag)
    return tags


def _token_score(token, name_words, name_text, tags, desc_text):
    """امتیاز یک کلمه جستجو برای یک کالا. صفر یعنی تطابقی نیست."""
    score = 0
    if token in name_words:
        score += 10          # کلمه کامل در نام
    elif token in name_text:
        score += 6           # بخشی از یک کلمه در نام (پیشوند یا میانه)
    if any(token == tag or token in tag.split() for tag in tags):
        score += 8           # هشتگ دقیقاً همین کلمه است
    elif any(token in tag for tag in tags):
        score += 4
    if token in desc_text:
        score += 2           # در توضیحات (کپشن)
    return score


def _vocabulary(products):
    words = set()
    for product in products:
        words.update(normalize(product.name).split())
        for tag in product_tags(product):
            words.update(tag.split())
    return words


def search(products, query):
    """
    خروجی: دیکشنری با کلیدهای
      items        : کالاهای پیدا شده به ترتیب امتیاز
      approximate  : True اگر نتایج فقط تطابق بخشی بودند
      suggestion   : پیشنهاد املای اصلاح‌شده اگر نتیجه‌ای نبود
    """
    tokens = tokenize(query)
    empty = {"items": [], "approximate": False, "suggestion": ""}
    if not tokens:
        return empty

    exact, partial = [], []
    for product in products:
        name_text = normalize(product.name)
        name_words = name_text.split()
        tags = product_tags(product)
        desc_text = normalize(getattr(product, "description", ""))
        scores = [_token_score(t, name_words, name_text, tags, desc_text) for t in tokens]
        if all(scores):
            exact.append((sum(scores), product))
        elif any(scores):
            partial.append((sum(scores), product))

    by_rank = lambda pair: (-pair[0], normalize(pair[1].name))
    if exact:
        return {"items": [p for _, p in sorted(exact, key=by_rank)], "approximate": False, "suggestion": ""}
    if partial:
        return {"items": [p for _, p in sorted(partial, key=by_rank)], "approximate": True, "suggestion": ""}

    # هیچ نتیجه‌ای نیست: کلمه‌های غلط املایی را با واژگان فروشگاه مقایسه می‌کنیم
    vocab = _vocabulary(products)
    corrected = []
    for token in tokens:
        match = difflib.get_close_matches(token, vocab, n=1, cutoff=0.72)
        corrected.append(match[0] if match else token)
    suggestion = " ".join(corrected)
    if suggestion == " ".join(tokens):
        suggestion = ""
    return {"items": [], "approximate": False, "suggestion": suggestion}

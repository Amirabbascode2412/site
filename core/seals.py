"""کد نمادها را بررسی می‌کند. HTML واردشده هرگز مستقیم چاپ نمی‌شود؛ فقط دو نشانی امن برداشته می‌شود."""
from html.parser import HTMLParser
from urllib.parse import urlsplit

ALLOWED_HOSTS = {"trustseal.enamad.ir", "enamad.ir", "zibal.ir", "www.zibal.ir", "gateway.zibal.ir"}


class _Parser(HTMLParser):
    href = src = ""

    def handle_starttag(self, tag, attrs):
        if tag == "a" and not self.href:
            self.href = dict(attrs).get("href") or ""
        if tag == "img" and not self.src:
            self.src = dict(attrs).get("src") or ""


def _safe(url):
    parts = urlsplit(url)
    return url if parts.scheme == "https" and parts.netloc.lower() in ALLOWED_HOSTS else ""


def parse_seal(code):
    """خروجی: {"href", "src"} یا None اگر کد معتبر نباشد."""
    code = (code or "").strip()
    if code.startswith("https://"):
        href, src = _safe(code), ""
    else:
        parser = _Parser()
        parser.feed(code)
        href, src = _safe(parser.href), _safe(parser.src)
    return {"href": href, "src": src} if href else None

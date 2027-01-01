"""میان‌افزار هدرهای امنیتی: سیاست منبع محتوا (CSP) و محدودیت‌های مرورگر."""
from urllib.parse import urlsplit

from django.conf import settings
from django.http import HttpResponsePermanentRedirect
from django.utils.encoding import iri_to_uri

# فقط منابع خود سایت مجازند؛ اسکریپت یا فریم خارجی اجرا نمی‌شود
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self'; "
    "img-src 'self' data: blob: https://trustseal.enamad.ir https://zibal.ir https://gateway.zibal.ir; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "form-action 'self' https://gateway.zibal.ir https://zibal.ir; "
    "frame-src 'self' https://gateway.zibal.ir https://zibal.ir; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "object-src 'none'; "
    "upgrade-insecure-requests"
)
PERMISSIONS_POLICY = "camera=(), microphone=(), geolocation=(), payment=(), usb=(), interest-cohort=()"


class SecurityHeadersMiddleware:
    @staticmethod
    def canonical_redirect(request):
        """نسخه‌های تکراری (www و page=1) با ۳۰۱ به آدرس اصلی می‌روند."""
        if request.method not in ("GET", "HEAD"):
            return None
        site = urlsplit(settings.SITE_URL)
        host = request.get_host()
        query = request.GET.copy()
        first_page = query.get("page") == "1"
        if first_page:
            del query["page"]
        other_host = host in (f"www.{site.netloc}", site.netloc.removeprefix("www.")) and host != site.netloc
        if not (first_page or other_host):
            return None
        path = request.path if request.path.startswith("//") is False else "/" + request.path.lstrip("/")
        url = iri_to_uri(path) + (f"?{query.urlencode()}" if query else "")
        return f"{site.scheme}://{site.netloc}{url}" if other_host else url

    def __init__(self, get_response):
        self.get_response = get_response
        self.admin_prefix = "/" + settings.ADMIN_URL.lstrip("/")

    def __call__(self, request):
        target = self.canonical_redirect(request)
        if target:
            return HttpResponsePermanentRedirect(target)
        response = self.get_response(request)
        # صفحه‌های شخصی و نتایج جستجو در گوگل ایندکس نشوند
        if request.path.startswith((self.admin_prefix, "/search/", "/cart/", "/checkout/", "/account/", "/login/",
                                    "/register/", "/invoice/", "/pay/")):
            response["X-Robots-Tag"] = "noindex, nofollow"
        response.setdefault("Permissions-Policy", PERMISSIONS_POLICY)
        response.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        response.setdefault("Cross-Origin-Resource-Policy", "same-origin")
        response.setdefault("X-Content-Type-Options", "nosniff")
        if not request.path.startswith(self.admin_prefix):
            response.setdefault("Content-Security-Policy", CONTENT_SECURITY_POLICY)
        return response

"""تست هدرهای امنیتی و محدودیت‌های ورود فایل."""
import io
import zipfile

from django.test import TestCase
from django.urls import reverse

from core import import_rules


class SecurityHeaderTests(TestCase):
    def test_site_pages_have_csp_and_frame_protection(self):
        response = self.client.get(reverse("home"))
        self.assertIn("default-src 'self'", response["Content-Security-Policy"])
        self.assertIn("frame-ancestors 'none'", response["Content-Security-Policy"])
        self.assertIn("camera=()", response["Permissions-Policy"])

    def test_no_inline_script_in_site_templates(self):
        html = self.client.get(reverse("home")).content.decode("utf-8")
        self.assertNotIn("onclick=", html)
        self.assertNotIn("onsubmit=", html)

    def test_zip_bomb_is_rejected(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("xl/sheet1.xml", b"0" * (import_rules.MAX_UNCOMPRESSED_BYTES + 1024))
        with self.assertRaises(ValueError):
            import_rules.parse_xlsx(buffer.getvalue())

    def test_non_zip_xlsx_is_rejected(self):
        with self.assertRaises(ValueError):
            import_rules.parse_xlsx(b"not a zip file")

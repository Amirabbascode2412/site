import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from openpyxl import Workbook

from core.models import Product, User

BACKEND = "django.contrib.auth.backends.ModelBackend"


def xlsx(*rows):
    book = Workbook()
    for row in rows:
        book.active.append(row)
    out = io.BytesIO()
    book.save(out)
    return SimpleUploadedFile("kala.xlsx", out.getvalue())


class ExcelAdminTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user_by_phone("09120000000", "م", "س")
        self.admin.is_staff = self.admin.is_superuser = True
        self.admin.save()
        self.url = reverse("admin:core_product_import")

    def upload(self, file, **extra):
        self.client.force_login(self.admin, backend=BACKEND)
        self.client.post(self.url, {"file": file})
        self.client.post(self.url, {"action": "save", **extra})

    def test_persian_headers_search_and_price_update(self):
        self.upload(xlsx(["نام", "قیمت"], ["سماور برقی", 1000]))
        self.assertContains(self.client.get(reverse("search"), {"q": "سماور"}), "سماور برقی")
        self.upload(xlsx(["نام", "قیمت"], ["سماور برقی", 2000]), update_prices="1")
        self.assertEqual(Product.objects.get().price, 2000)

    def test_anonymous_and_customer_blocked(self):
        self.assertEqual(self.client.post(self.url, {"file": xlsx(["نام", "قیمت"], ["a", 1])}).status_code, 302)
        user = User.objects.create_user_by_phone("09121111111", "ع", "ر")
        self.client.force_login(user, backend=BACKEND)
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.assertFalse(Product.objects.exists())

    def test_bad_and_huge_files_rejected(self):
        for file in (SimpleUploadedFile("x.xlsx", b"not a zip"), SimpleUploadedFile("x.csv", b"a" * (3 * 1024 * 1024)),
                     SimpleUploadedFile("x.exe", b"MZ")):
            self.upload(file)
        self.assertFalse(Product.objects.exists())

    def test_script_name_is_escaped_in_search(self):
        self.upload(xlsx(["name", "price"], ["<script>alert(1)</script> کتری", 5]))
        response = self.client.get(reverse("search"), {"q": "کتری"})
        self.assertNotContains(response, "<script>alert(1)")

    def test_dashboard_and_guide(self):
        self.client.force_login(self.admin, backend=BACKEND)
        self.assertContains(self.client.get(reverse("admin:index")), self.url)
        self.assertEqual(self.client.get(reverse("admin_guide")).status_code, 200)

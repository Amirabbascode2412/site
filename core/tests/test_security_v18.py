from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from core.admin import CategoryForm
from core.models import Category, Product, SiteSettings, User
from core.utils import clean_uploaded_icon, clean_uploaded_image

BACKEND = "django.contrib.auth.backends.ModelBackend"


class NewFeatureSecurityTests(TestCase):
    def test_fake_svg_and_huge_images_are_rejected(self):
        huge = BytesIO()
        Image.new("1", (8000, 7000)).save(huge, "PNG")
        svg = b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>'
        for cleaner in (clean_uploaded_image, clean_uploaded_icon):
            for data in (svg, b"<?php echo 1; ?>", huge.getvalue()):
                with self.assertRaises(ValidationError):
                    cleaner(SimpleUploadedFile("photo.png", data))

    def test_category_color_cannot_inject_css_or_html(self):
        for bad in ('red;background:url(x)', '"><script>', "#12"):
            form = CategoryForm(data={"name": "x", "color": bad, "order": 0})
            self.assertFalse(form.is_valid(), bad)
            self.assertIn("color", form.errors)

    def test_social_links_reject_script_urls(self):
        for name in ("instagram_url", "telegram_url", "whatsapp_url", "eitaa_url"):
            with self.assertRaises(ValidationError):
                SiteSettings._meta.get_field(name).formfield().clean("javascript:alert(1)")

    def test_category_page_hides_inactive_products_and_escapes_name(self):
        category = Category.objects.create(name="<b>x</b>")
        Product.objects.create(category=category, name="پنهان‌شده", price=1, is_active=False)
        page = self.client.get(reverse("category", args=[category.slug]))
        self.assertNotContains(page, "پنهان‌شده")
        self.assertNotContains(page, "<b>x</b>")

    def test_normal_user_cannot_add_category(self):
        user = User.objects.create_user_by_phone("09121111111", "علی", "رضایی")
        self.client.force_login(user, backend=BACKEND)
        response = self.client.post(reverse("admin:core_category_add"), {"name": "نفوذ", "color": "#000000", "order": 0})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Category.objects.filter(name="نفوذ").exists())

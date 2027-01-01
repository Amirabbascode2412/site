"""تست‌های حمله: XSS، CSRF، دسترسی به داده دیگران، ریدایرکت باز، دستکاری پرداخت و دسترسی پنل."""
from io import BytesIO
from unittest import mock

from django.contrib.auth.models import Permission
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from core import services
from core.models import CartItem, Category, Comment, Order, Payment, Product, User
from core.utils import clean_uploaded_image

BACKEND = "django.contrib.auth.backends.ModelBackend"
XSS = "<script>alert(1)</script>"


class AttackTests(TestCase):
    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_user_by_phone("09121111111", "علی", "رضایی")
        self.attacker = User.objects.create_user_by_phone("09122222222", "رضا", "کریمی")
        self.product = Product.objects.create(category=Category.objects.create(name="خانه"), name="دیگ", price=1000)
        self.item = CartItem.objects.create(cart=services.cart_for(self.owner), product=self.product)
        self.order = Order.objects.create(user=self.owner, total=1000)
        Payment.objects.create(order=self.order, authority="A1", amount=1000)

    def login(self, user):
        self.client.force_login(user, backend=BACKEND)

    def test_xss_is_escaped_in_comments_and_search(self):
        Comment.objects.create(product=self.product, user=self.owner, body=XSS, is_approved=True)
        page = self.client.get(reverse("product_detail", args=[self.product.slug]))
        self.assertNotContains(page, XSS)
        self.assertNotContains(self.client.get(reverse("search"), {"q": XSS}), XSS)

    def test_csrf_token_is_required(self):
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.owner, backend=BACKEND)
        for url in (reverse("cart_add", args=[self.product.pk]), reverse("delete_account"),
                    reverse("logout"), reverse("checkout")):
            self.assertEqual(strict.post(url).status_code, 403, url)

    def test_state_changes_reject_get(self):
        self.login(self.owner)
        for url in (reverse("cart_add", args=[self.product.pk]), reverse("delete_account"), reverse("logout")):
            self.assertEqual(self.client.get(url).status_code, 405, url)

    def test_private_pages_require_login(self):
        for name in ("account", "cart", "checkout", "complete_profile"):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302, name)
            self.assertIn(reverse("login"), response.url)

    def test_cannot_touch_someone_elses_cart_or_payment(self):
        self.login(self.attacker)
        self.assertEqual(self.client.post(reverse("cart_update", args=[self.item.pk]), {"quantity": 9}).status_code, 404)
        self.assertEqual(self.client.post(reverse("cart_remove", args=[self.item.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("payment_callback"), {"Authority": "A1", "Status": "OK"}).status_code, 404)
        self.item.refresh_from_db()
        self.assertEqual(self.item.quantity, 1)

    def test_forged_payment_callback_does_not_pay(self):
        self.login(self.owner)
        with mock.patch("core.payments.verify_payment", return_value=(False, "")):
            self.client.get(reverse("payment_callback"), {"Authority": "A1", "Status": "OK"})
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PENDING)

    def test_no_open_redirect(self):
        self.login(self.owner)
        for target in ("https://evil.example", "//evil.example", "javascript:alert(1)"):
            response = self.client.post(reverse("cart_add", args=[self.product.pk]), {"next": target})
            self.assertEqual(response.url, reverse("cart"), target)

    def test_quantity_is_capped(self):
        self.login(self.owner)
        self.client.post(reverse("cart_update", args=[self.item.pk]), {"quantity": "999999999"})
        self.item.refresh_from_db()
        self.assertEqual(self.item.quantity, 20)

    def test_fake_and_disallowed_images_are_rejected(self):
        gif = BytesIO()
        Image.new("RGB", (2, 2)).save(gif, "GIF")
        for data in (b"<?php echo 1; ?>", gif.getvalue()):
            with self.assertRaises(ValidationError):
                clean_uploaded_image(SimpleUploadedFile("photo.jpg", data))

    @override_settings(ADMIN_2FA_REQUIRED=False)
    def test_view_only_staff_cannot_run_actions(self):
        staff = User.objects.create_user_by_phone("09123333333", "کارمند", "فروش")
        staff.is_staff = True
        staff.save()
        staff.user_permissions.add(Permission.objects.get(codename="view_order", content_type__app_label="core"))
        self.login(staff)
        self.client.post(reverse("admin:core_order_changelist"),
                         {"action": "cancel_orders", "_selected_action": [self.order.pk], "index": "0"})
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PENDING)

    def test_normal_user_cannot_open_admin(self):
        self.login(self.attacker)
        self.assertEqual(self.client.get(reverse("admin:core_order_changelist")).status_code, 302)

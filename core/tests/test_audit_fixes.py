import time
from datetime import timedelta
from unittest.mock import patch

import requests
from django.contrib.messages import get_messages
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core import services, totp
from core.crypto import keyed_hash
from core.models import Category, Order, OrderItem, OTPCode, Product, User
from core.sms import SMSError, _send_kavenegar

PHONE = "09120000000"


class AuditFixTests(TestCase):
    def test_staff_cannot_login_with_sms_code(self):
        user = User.objects.create_user_by_phone(PHONE, "مدیر", "سایت")
        user.is_staff = True
        user.save()
        phone_hash = keyed_hash(PHONE)
        OTPCode.objects.create(phone_hash=phone_hash, code_hash=keyed_hash(f"{phone_hash}:123456"))
        session = self.client.session
        session["otp_phone"] = PHONE
        session.save()
        response = self.client.post(reverse("login_verify"), {"code": "123456"})
        self.assertRedirects(response, reverse("admin:login"), fetch_redirect_response=False)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertTrue(list(get_messages(response.wsgi_request)))

    def test_same_and_long_names_get_valid_unique_slugs(self):
        first = Category.objects.create(name="الف")
        second = Category.objects.create(name="ب")
        name = "یخچال " * 20
        a = Product.objects.create(category=first, name=name, price=1)
        b = Product.objects.create(category=second, name=name, price=1)
        self.assertNotEqual(a.slug, b.slug)
        self.assertLessEqual(len(b.slug), 50)

    def test_account_deletion_erases_email(self):
        user = User.objects.create_user_by_phone(PHONE)
        user.email = "a@example.com"
        user.save()
        user.soft_delete()
        user.refresh_from_db()
        self.assertEqual(user.email, "")


class SMSLogTests(SimpleTestCase):
    @override_settings(KAVENEGAR_API_KEY="SECRET-KEY-123")
    def test_api_key_is_not_logged(self):
        error = requests.ConnectionError("https://api.kavenegar.com/v1/SECRET-KEY-123/verify/lookup.json")
        with patch("core.sms.requests.post", side_effect=error), self.assertLogs("core.sms", "ERROR") as logs:
            with self.assertRaises(SMSError):
                _send_kavenegar(PHONE, "123456")
        self.assertNotIn("SECRET-KEY-123", "\n".join(logs.output))


class BypassTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user_by_phone(PHONE, "علی", "رضایی")
        self.product = Product.objects.create(category=Category.objects.create(name="خانه"), name="دیگ", price=1000)
        self.order = Order.objects.create(user=self.user, total=1000)
        OrderItem.objects.create(order=self.order, product=self.product, product_name="دیگ", unit_price=1000, quantity=1)

    def test_old_or_repriced_order_is_not_payable(self):
        self.assertTrue(services.order_still_payable(self.order))
        self.product.price = 2000
        self.product.save()
        self.assertFalse(services.order_still_payable(self.order))
        self.product.price = 1000
        self.product.save()
        self.order.created_at = timezone.now() - timedelta(hours=1)
        self.assertFalse(services.order_still_payable(self.order))

    def test_tampered_address_id_is_ignored(self):
        for bad in ("abc", "²", "9" * 40, None):
            self.assertIsNone(services.user_address_for_order(self.user, bad))

    def test_older_code_dies_after_successful_login(self):
        phone_hash = keyed_hash(PHONE)
        for code in ("111111", "222222"):
            OTPCode.objects.create(phone_hash=phone_hash, code_hash=keyed_hash(f"{phone_hash}:{code}"))
        self.assertTrue(services.verify_otp(PHONE, "222222"))
        self.assertFalse(services.verify_otp(PHONE, "111111"))


@override_settings(ADMIN_2FA_REQUIRED=True)
class Admin2FATests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_user_by_phone(PHONE, "مدیر", "سایت")
        self.admin.is_staff = self.admin.is_superuser = True
        self.admin.totp_secret = totp.new_secret()
        self.admin.set_password("A-long-test-password-42")
        self.admin.save()

    def login(self, code):
        data = {"username": PHONE, "password": "A-long-test-password-42", "otp_code": code}
        self.client.post(reverse("admin:login"), data)
        return self.client.get(reverse("admin:index")).status_code

    def test_password_alone_is_not_enough(self):
        self.assertEqual(self.login(""), 302)

    def test_correct_code_opens_admin_once(self):
        code = totp.code_at(self.admin.totp_secret, int(time.time() // 30))
        self.assertEqual(self.login(code), 200)
        self.client.logout()
        self.assertEqual(self.login(code), 302)

    def test_session_without_second_factor_is_refused(self):
        self.client.force_login(self.admin, backend="django.contrib.auth.backends.ModelBackend")
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)


@override_settings(ADMIN_2FA_REQUIRED=False)
class Admin2FAOffTests(TestCase):
    def test_login_page_has_no_code_field(self):
        self.assertNotContains(self.client.get(reverse("admin:login")), "otp_code")

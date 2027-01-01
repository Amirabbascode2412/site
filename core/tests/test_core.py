"""تست‌های اصلی: رمزنگاری، نرمال‌سازی شماره، ورود با کد، سبد، سفارش و حذف نرم."""
import io
import tempfile
from unittest import mock

from cryptography.fernet import Fernet
from django.test import TestCase, override_settings
from django.urls import reverse

from core import services
from core.crypto import decrypt_text, encrypt_text, keyed_hash
from core.models import Address, Category, CartItem, Order, OTPCode, Product, SiteSettings, User
from core.utils import normalize_phone


class CryptoTests(TestCase):
    def test_roundtrip_and_ciphertext_differs(self):
        token = encrypt_text("تهران")
        self.assertNotIn("تهران", token)
        self.assertEqual(decrypt_text(token), "تهران")

    def test_hash_is_stable_and_not_plaintext(self):
        self.assertEqual(keyed_hash("09121234567"), keyed_hash("09121234567"))
        self.assertNotIn("09121234567", keyed_hash("09121234567"))


class PhoneTests(TestCase):
    def test_persian_digits_and_prefix_are_normalized(self):
        self.assertEqual(normalize_phone("۰۹۱۲۳۴۵۶۷۸۹"), "09123456789")
        self.assertEqual(normalize_phone("+989123456789"), "09123456789")
        self.assertIsNone(normalize_phone("12345"))


class ShopFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user_by_phone("09121111111", "علی", "رضایی")
        category = Category.objects.create(name="آشپزخانه")
        self.product = Product.objects.create(category=category, name="قابلمه", price=500_000)
        self.client.force_login(self.user, backend="django.contrib.auth.backends.ModelBackend")

    def test_checkout_requires_address(self):
        self.client.post(reverse("cart_add", args=[self.product.pk]))
        response = self.client.get(reverse("checkout"))
        self.assertRedirects(response, reverse("complete_profile"))

    def test_out_of_stock_product_cannot_be_ordered(self):
        self.product.in_stock = False
        self.product.save()
        self.client.post(reverse("cart_add", args=[self.product.pk]))
        self.assertFalse(CartItem.objects.exists())

    def test_order_snapshots_address_and_totals(self):
        address = Address.objects.create(
            user=self.user, province="تهران", city="تهران", street="ولیعصر",
            plate="۱۲", postal_code="1234567890",
        )
        self.client.post(reverse("cart_add", args=[self.product.pk]))
        cart = services.cart_for(self.user)
        order = services.create_order(self.user, cart, address)
        self.assertEqual(order.total, 500_000)
        self.assertEqual(Order.objects.get(pk=order.pk).street, "ولیعصر")

    def test_soft_delete_keeps_orders_and_removes_personal_data(self):
        address = Address.objects.create(
            user=self.user, province="ت", city="ت", street="خ", plate="۱", postal_code="1234567890",
        )
        cart = services.cart_for(self.user)
        self.client.post(reverse("cart_add", args=[self.product.pk]))
        order = services.create_order(self.user, cart, address)
        number = order.number
        self.user.soft_delete()
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "")
        self.assertFalse(self.user.is_active)
        self.assertTrue(Order.objects.filter(number=number).exists())


class OTPTests(TestCase):
    @override_settings(DEBUG=True, SMS_BACKEND="console")
    def test_otp_flow_creates_user_and_logs_in(self):
        with mock.patch("core.services.send_otp") as sender:
            self.client.post(reverse("login"), {"phone": "09123334444"})
        code = sender.call_args[0][1]
        session = self.client.session
        self.assertEqual(session["otp_phone"], "09123334444")
        response = self.client.post(reverse("login_verify"), {"code": code})
        self.assertRedirects(response, reverse("register"), fetch_redirect_response=False)
        self.assertTrue(User.objects.filter(phone_hash=keyed_hash("09123334444")).exists())

    def test_wrong_code_is_rejected_and_code_stored_as_hash(self):
        with mock.patch("core.services.send_otp"):
            services.issue_otp("09125556666", "127.0.0.1")
        otp = OTPCode.objects.get()
        self.assertNotIn("09125556666", otp.code_hash)
        self.assertFalse(services.verify_otp("09125556666", "000000"))

    def test_rate_limit_blocks_fourth_request(self):
        with mock.patch("core.services.send_otp"):
            for _ in range(3):
                services.issue_otp("09127778888", "10.0.0.1")
            with self.assertRaises(services.OTPError):
                services.issue_otp("09127778888", "10.0.0.1")


class BackupTests(TestCase):
    def test_backup_file_is_encrypted_and_pruned(self):
        from django.core.management import call_command
        with tempfile.TemporaryDirectory() as tmp, override_settings(BACKUP_DIR=tmp, BACKUP_KEEP=2):
            for _ in range(3):
                call_command("backup_orders", stdout=io.StringIO())
            from pathlib import Path
            files = list(Path(tmp).glob("orders-*.bin"))
            self.assertLessEqual(len(files), 2)
            from django.conf import settings
            plain = Fernet(settings.FIELD_ENCRYPTION_KEY.encode()).decrypt(files[0].read_bytes())
            self.assertIn(b"invoices", plain)

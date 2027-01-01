from django.core.cache import cache
from django.test import Client, TestCase
from django.urls import reverse

from core.models import Address, CartItem, Category, Order, Product, SupportMessage, User
from core import services

BACKEND = "django.contrib.auth.backends.ModelBackend"


class SecurityTests(TestCase):
    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_user_by_phone("09121111111", "علی", "رضایی")
        self.other = User.objects.create_user_by_phone("09122222222", "رضا", "کریمی")
        self.address = Address.objects.create(user=self.owner, province="تهران", city="تهران",
                                              street="ولیعصر", plate="1", postal_code="1234567890")
        product = Product.objects.create(category=Category.objects.create(name="خانه"), name="دیگ", price=1000)
        CartItem.objects.create(cart=services.cart_for(self.owner), product=product)

    def buy(self, **extra):
        self.client.force_login(self.owner, backend=BACKEND)
        return self.client.post(reverse("checkout"), {"address": self.address.pk, "email": "buyer@example.com", **extra})

    def test_rules_are_enforced_on_server(self):
        self.buy()
        self.assertFalse(Order.objects.exists())
        self.buy(accept_rules="on")
        self.assertTrue(Order.objects.exists())

    def test_other_user_cannot_open_order(self):
        self.buy(accept_rules="on")
        number = Order.objects.get().number
        self.client.force_login(self.other, backend=BACKEND)
        for name in ("invoice", "payment_start"):
            self.assertEqual(self.client.get(reverse(name, args=[number])).status_code, 404)

    def test_csrf_and_admin_protected(self):
        strict = Client(enforce_csrf_checks=True)
        self.assertEqual(strict.post(reverse("contact"), {}).status_code, 403)
        self.client.force_login(self.other, backend=BACKEND)
        self.assertEqual(self.client.get(reverse("admin_help")).status_code, 302)

    def test_contact_rate_limit(self):
        for _ in range(8):
            self.client.post(reverse("contact"), {"name": "a", "phone": "09121111111", "subject": "s", "message": "<script>1</script>", "body": "متن"})
        self.assertLessEqual(SupportMessage.objects.count(), 5)

    def test_sms_bombing_is_limited(self):
        from unittest import mock
        with mock.patch("core.services.send_otp") as sender:
            for _ in range(10):
                self.client.post(reverse("login"), {"phone": "09123334444"})
        self.assertTrue(1 <= sender.call_count <= 5, sender.call_count)

    def test_order_keeps_contact_email_and_readable_phone(self):
        self.buy(accept_rules="on")
        order = Order.objects.get()
        self.assertEqual(order.email, "buyer@example.com")
        self.assertEqual(order.phone, "09121111111")  # شماره برای تماس فروشنده قابل خواندن است

    def test_checkout_requires_valid_email(self):
        self.buy(accept_rules="on", email="not-an-email")
        self.assertFalse(Order.objects.exists())

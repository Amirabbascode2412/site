from unittest import mock

from django.contrib.admin.sites import site
from django.test import RequestFactory, TestCase
from django.urls import resolve

from core import payments
from core.models import Category, Product, User


class HardeningTests(TestCase):
    def test_callback_route(self):
        self.assertEqual(resolve("/pay/callback/").url_name, "payment_callback")

    def test_amount_is_toman(self):
        with mock.patch("core.payments.requests.post") as post:
            post.return_value.json.return_value = {}
            payments.request_payment(1000, "d", "http://x", "09121111111")
        self.assertEqual(post.call_args.kwargs["json"]["currency"], "IRT")

    def test_persian_slug_page(self):
        p = Product.objects.create(category=Category.objects.create(name="خانه"), name="دیگ بزرگ", price=1)
        self.assertEqual(self.client.get(f"/product/{p.slug}/").status_code, 200)

    def test_lockout_uses_real_ip(self):
        from axes.helpers import get_client_ip_address
        request = RequestFactory().get("/", HTTP_X_FORWARDED_FOR="6.6.6.6, 5.5.5.5")
        self.assertEqual(get_client_ip_address(request), "5.5.5.5")

    def test_staff_cannot_escalate(self):
        request = RequestFactory().get("/")
        request.user = User(is_staff=True)
        self.assertIn("is_superuser", site._registry[User].get_readonly_fields(request, User()))

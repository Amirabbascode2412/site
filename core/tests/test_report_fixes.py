from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse

from core import services
from core.models import Category


class ReportFixTests(TestCase):
    def test_csp_has_no_unsafe_inline_and_home_has_no_inline_style(self):
        Category.objects.create(name="آشپزخانه", color="#123456")
        page = self.client.get(reverse("home"))
        self.assertNotIn("unsafe-inline", page["Content-Security-Policy"])
        self.assertContains(page, 'fill="#123456"')
        self.assertNotContains(page, "style=")

    @override_settings(SMS_DAILY_LIMIT=2)
    def test_total_sms_cap_stops_many_numbers(self):
        with mock.patch("core.services.send_otp") as send:
            services.issue_otp("09121111111", "10.0.0.1")
            services.issue_otp("09122222222", "10.0.0.2")
            with self.assertRaises(services.OTPError):
                services.issue_otp("09123333333", "10.0.0.3")
        self.assertEqual(send.call_count, 2)

from unittest import mock

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from core import gateways
from core.models import SiteSettings
from core.seals import parse_seal

SEAL = ("<a referrerpolicy='origin' href='https://trustseal.enamad.ir/?id=1&Code=a'>"
        "<img src='https://trustseal.enamad.ir/logo.aspx?id=1&Code=a'></a>")


class UpdateTests(TestCase):
    def test_seal_shown_and_bad_code_rejected(self):
        shop = SiteSettings.load()
        shop.enamad_code = SEAL
        shop.full_clean()
        shop.save()
        self.assertContains(self.client.get(reverse("about")), "trustseal.enamad.ir/logo.aspx")
        for bad in ("<script>alert(1)</script>", "<a href='javascript:x'>a</a>", "https://evil.com"):
            self.assertIsNone(parse_seal(bad))
        shop.enamad_code = "<script>x</script>"
        with self.assertRaises(ValidationError):
            shop.full_clean()

    def test_otp_page_has_timer(self):
        with mock.patch("core.services.send_otp"):
            response = self.client.post(reverse("login"), {"phone": "09123334444"}, follow=True)
        self.assertContains(response, 'data-seconds="')
        self.assertContains(response, "ارسال دوباره کد")

    def test_unfinished_gateways_hidden(self):
        self.assertEqual([g["key"] for g in gateways.available()], ["zarinpal"])

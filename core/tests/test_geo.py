from django.test import SimpleTestCase

from core.forms import AddressForm
from core.geo import IRAN_CITIES

BASE = {"street": "ولیعصر", "plate": "12", "postal_code": "1234567890"}


class GeoTests(SimpleTestCase):
    def test_all_provinces(self):
        self.assertEqual(len(IRAN_CITIES), 31)

    def test_city_must_belong_to_province(self):
        self.assertTrue(AddressForm({**BASE, "province": "فارس", "city": "شیراز"}).is_valid())
        self.assertIn("city", AddressForm({**BASE, "province": "فارس", "city": "تبریز"}).errors)

import unittest
from core import validators as v  # noqa: E402
from django.core.exceptions import ValidationError
def ok(f,x):
    try: f(x); return True
    except ValidationError: return False
class T(unittest.TestCase):
    def test_names(self):
        self.assertTrue(ok(v.validate_persian_name,"علی"))
        self.assertTrue(ok(v.validate_persian_name,"محمد امین"))
        self.assertTrue(ok(v.validate_persian_name,"فاطمه‌زهرا"))
        self.assertFalse(ok(v.validate_persian_name,"Ali"))
        self.assertFalse(ok(v.validate_persian_name,"علی1"))
        self.assertFalse(ok(v.validate_persian_name,"<script>"))
    def test_text(self):
        self.assertTrue(ok(v.validate_persian_text,"ولیعصر، کوچه ۱۲"))
        self.assertTrue(ok(v.validate_persian_text,"تهران"))
        self.assertFalse(ok(v.validate_persian_text,"Tehran"))
        self.assertFalse(ok(v.validate_persian_text,"<b>x</b>"))
    def test_plate_postal(self):
        self.assertTrue(ok(v.validate_plate,"۱۲۳"))
        self.assertFalse(ok(v.validate_plate,"12a"))
        self.assertFalse(ok(v.validate_plate,"123456"))
        self.assertTrue(ok(v.validate_postal_code,"۱۲۳۴۵۶۷۸۹۰"))
        self.assertFalse(ok(v.validate_postal_code,"123"))
    def test_otp(self):
        self.assertTrue(ok(v.validate_otp_code,"123456"))
        self.assertFalse(ok(v.validate_otp_code,"12345a"))
if __name__ == "__main__":
    unittest.main()

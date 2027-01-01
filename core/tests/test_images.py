import os
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from PIL import Image

from core.utils import MAX_SIDE, TARGET_BYTES, clean_uploaded_icon, clean_uploaded_image


class ImageLimitTests(SimpleTestCase):
    def upload(self, image, fmt, **options):
        buffer = BytesIO()
        image.save(buffer, fmt, **options)
        return SimpleUploadedFile("photo", buffer.getvalue())

    def test_large_noisy_photo_is_reduced(self):
        noisy = Image.frombytes("RGB", (1800, 1800), os.urandom(1800 * 1800 * 3))
        result = clean_uploaded_image(self.upload(noisy, "JPEG", quality=70))
        self.assertLessEqual(result.size, TARGET_BYTES)
        self.assertLessEqual(max(Image.open(result).size), MAX_SIDE)

    def test_transparency(self):
        clear = Image.new("RGBA", (400, 400), (0, 0, 0, 0))
        photo = Image.open(clean_uploaded_image(self.upload(clear, "PNG")))
        self.assertGreater(photo.getpixel((0, 0))[0], 240)
        icon = Image.open(clean_uploaded_icon(self.upload(clear, "PNG")))
        self.assertEqual(icon.convert("RGBA").getpixel((0, 0))[3], 0)
        self.assertLessEqual(max(icon.size), 256)

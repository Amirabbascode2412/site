import json
import re

from django.test import TestCase
from django.urls import reverse

from core.models import Category, Product


class SeoTests(TestCase):
    def setUp(self):
        category = Category.objects.create(name="آشپزخانه")
        self.product = Product.objects.create(category=category, name="دیگ </script><b>", price=1000)
        self.hidden = Product.objects.create(category=category, name="پنهان", price=1, is_active=False)

    def test_sitemap_and_robots(self):
        xml = self.client.get("/sitemap.xml").content.decode()
        self.assertIn(reverse("product_detail", args=[self.product.slug]), xml)
        self.assertNotIn(reverse("product_detail", args=[self.hidden.slug]), xml)
        self.assertContains(self.client.get("/robots.txt"), "Sitemap:")

    def test_product_page_has_safe_structured_data(self):
        page = self.client.get(reverse("product_detail", args=[self.product.slug])).content.decode()
        raw = re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S).group(1)
        data = json.loads(raw)
        self.assertEqual(data["name"], self.product.name)
        self.assertEqual(data["offers"]["price"], 10000)
        self.assertIn('rel="canonical"', page)

    def test_private_pages_are_noindex(self):
        self.assertIn("noindex", self.client.get(reverse("search"))["X-Robots-Tag"])
        self.assertFalse(self.client.get(reverse("home")).has_header("X-Robots-Tag"))

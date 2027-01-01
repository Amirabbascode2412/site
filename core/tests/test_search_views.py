"""تست‌های یکپارچه‌ی صفحه جستجو و پیشنهاد زنده (با پایگاه داده)."""
from django.test import TestCase
from django.urls import reverse

from core.models import Category, Product


class SearchViewTests(TestCase):
    def setUp(self):
        cat = Category.objects.create(name="آشپزخانه")
        self.fridge = Product.objects.create(category=cat, name="یخچال سفید", price=1000,
                                             description="دو درب #یخچال", is_active=True)
        Product.objects.create(category=cat, name="کالای مخفی", price=5, description="#مخفی", is_active=False)

    def test_search_page_finds_hashtag(self):
        response = self.client.get(reverse("search"), {"q": "#یخچال"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "یخچال سفید")

    def test_inactive_products_are_hidden(self):
        response = self.client.get(reverse("search"), {"q": "مخفی"})
        self.assertNotContains(response, "کالای مخفی")

    def test_long_query_is_truncated_not_crashing(self):
        response = self.client.get(reverse("search"), {"q": "الف " * 500})
        self.assertEqual(response.status_code, 200)

    def test_suggest_returns_json_and_ignores_short_queries(self):
        self.assertEqual(self.client.get(reverse("search_suggest"), {"q": "ی"}).json(), {"items": []})
        items = self.client.get(reverse("search_suggest"), {"q": "یخچال"}).json()["items"]
        self.assertEqual(items[0]["name"], "یخچال سفید")

    def test_search_output_is_escaped(self):
        response = self.client.get(reverse("search"), {"q": "<script>alert(1)</script>"})
        self.assertNotContains(response, "<script>alert(1)</script>")

from django.test import TestCase
from django.urls import reverse

from core.models import Category, Product


class FilterTests(TestCase):
    def test_filters_and_specs(self):
        cat = Category.objects.create(name="آشپزخانه")
        a = Product.objects.create(category=cat, name="قابلمه", price=1000, brand="الف", specs="جنس: استیل\nخط خراب")
        Product.objects.create(category=cat, name="ماهیتابه", price=5000, brand="ب", in_stock=False)
        url = reverse("category", args=[cat.slug])
        for query in ({"brand": "الف"}, {"max": "۲۰۰۰"}, {"stock": "1"}):
            self.assertEqual([p.pk for p in self.client.get(url, query).context["products"]], [a.pk])
        self.assertEqual(len(self.client.get(url, {"min": "abc"}).context["products"]), 2)
        self.assertEqual(a.spec_rows, [("برند", "الف"), ("جنس", "استیل")])

from django.test import TestCase
from django.urls import reverse

from core.models import Category, Product


class MenuTests(TestCase):
    def test_menu_lists_active_products_by_category(self):
        category = Category.objects.create(name="آشپزخانه")
        Product.objects.create(category=category, name="قابلمه", price=1)
        Product.objects.create(category=category, name="کالای پنهان", price=1, is_active=False)
        response = self.client.get(reverse("about"))
        url = reverse("category", args=[category.slug])
        self.assertContains(response, f'<a href="{url}">آشپزخانه</a>', html=True)
        self.assertNotContains(response, "قابلمه")  # کالاها فقط در صفحه دسته دیده می‌شوند
        page = self.client.get(url)
        self.assertContains(page, "قابلمه")
        self.assertNotContains(page, "کالای پنهان")

    def test_empty_search_offers_support(self):
        response = self.client.get(reverse("search"), {"q": "ششششش"})
        self.assertContains(response, "پشتیبانی پیام دهید")

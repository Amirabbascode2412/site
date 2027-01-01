from django.test import TestCase

from core.models import Category, Product


class SeoExtraTests(TestCase):
    def test_structured_data_related_and_robots(self):
        category = Category.objects.create(name="خانه")
        first = Product.objects.create(category=category, name="دیگ", price=1000)
        Product.objects.create(category=category, name="تابه", price=1000)
        self.assertContains(self.client.get("/"), '"@type": "Store"')
        page = self.client.get(f"/product/{first.slug}/")
        self.assertContains(page, "BreadcrumbList")
        self.assertContains(page, "کالاهای مشابه")
        self.assertContains(self.client.get("/robots.txt"), "Disallow: /cart/")

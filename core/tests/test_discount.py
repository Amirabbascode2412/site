from django.test import TestCase
from django.urls import reverse

from core import services
from core.models import CartItem, Category, Product, User


class DiscountTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user_by_phone("09121111111", "علی", "رضایی")
        self.product = Product.objects.create(
            category=Category.objects.create(name="خانه"), name="دیگ", price=1000, discount_percent=25
        )
        CartItem.objects.create(cart=services.cart_for(self.user), product=self.product, quantity=2)
        self.client.force_login(self.user, backend="django.contrib.auth.backends.ModelBackend")

    def test_discounted_price_is_what_gets_charged(self):
        self.assertEqual(self.product.final_price, 750)
        _, subtotal, _ = services.cart_totals(services.cart_for(self.user))
        self.assertEqual(subtotal, 1500)

    def test_product_page_shows_old_price_and_percent(self):
        page = self.client.get(reverse("product_detail", args=[self.product.slug]))
        self.assertContains(page, 'class="old-price">1000<')
        self.assertContains(page, "25٪ تخفیف")

    def test_account_shows_cart(self):
        page = self.client.get(reverse("account"))
        self.assertContains(page, "دیگ")
        self.assertContains(page, "جمع کالاها:")

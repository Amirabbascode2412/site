from django.test import TestCase
from django.urls import reverse

from core import services
from core.models import Address, CartItem, Category, DiscountCode, Product, User


class CodeAndStockTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user_by_phone("09121111111", "علی", "رضایی")
        cat = Category.objects.create(name="خانه")
        self.pot = Product.objects.create(category=cat, name="دیگ", price=1000, stock=2)
        pan = Product.objects.create(category=cat, name="تابه", price=500)
        cart = services.cart_for(self.user)
        CartItem.objects.create(cart=cart, product=self.pot, quantity=2)
        CartItem.objects.create(cart=cart, product=pan, quantity=1)
        self.address = Address.objects.create(user=self.user, province="a", city="b", street="c", plate="1", postal_code="1234567890")
        DiscountCode.objects.create(code="yalda", percent=10, product=self.pot, reason="یلدا")

    def order(self):
        return services.create_order(self.user, services.cart_for(self.user), self.address, code_text="Yalda")

    def test_code_applies_only_to_its_product_and_stock_drops_once(self):
        order = self.order()
        self.assertEqual((order.discount_amount, order.total - order.shipping_cost), (200, 2300))
        self.assertTrue(services.mark_order_paid(order, "A", "1"))
        self.assertFalse(services.mark_order_paid(order, "A", "1"))
        self.pot.refresh_from_db()
        self.assertEqual((self.pot.stock, self.pot.in_stock), (0, False))
        self.assertEqual(DiscountCode.objects.get().used_count, 1)
        services.restore_stock(order)
        services.restore_stock(order)
        self.pot.refresh_from_db()
        self.assertEqual(self.pot.stock, 2)

    def test_checkout_apply_button_shows_discount(self):
        self.client.force_login(self.user, backend="django.contrib.auth.backends.ModelBackend")
        page = self.client.post(reverse("checkout"), {"code": "yalda", "apply_code": ""})
        self.assertContains(page, "یلدا")

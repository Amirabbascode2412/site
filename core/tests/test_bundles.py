from django.test import TestCase
from django.urls import reverse

from core import services
from core.models import Address, Bundle, BundleItem, Category, DiscountCode, Product, SiteSettings, User


class BundleTests(TestCase):
    def test_bundle_buy_and_no_stacking(self):
        user = User.objects.create_user_by_phone("09121111111", "علی", "رضایی")
        cat = Category.objects.create(name="آشپزخانه")
        pot = Product.objects.create(category=cat, name="قابلمه", price=1000)
        bundle = Bundle.objects.create(name="اقتصادی", percent=10)
        BundleItem.objects.create(bundle=bundle, product=pot, quantity=2)
        self.client.force_login(user, backend="django.contrib.auth.backends.ModelBackend")
        for url in (reverse("bundles"), reverse("bundle", args=[bundle.slug])):
            self.assertContains(self.client.get(url), "اقتصادی")
        self.client.post(reverse("bundle_add", args=[bundle.slug]))
        self.assertContains(self.client.get(reverse("cart")), "تخفیف پکیج")
        address = Address.objects.create(user=user, province="a", city="b", street="c", plate="1", postal_code="1234567890")
        DiscountCode.objects.create(code="SMALL", percent=5)
        self.assertContains(self.client.post(reverse("checkout"), {"code": "small", "apply_code": ""}), "جمع نمی‌شود")
        order = services.create_order(user, services.cart_for(user), address, code_text="small")
        self.assertEqual((order.discount_amount, order.discount_code), (200, ""))
        self.assertTrue(services.order_still_payable(order))
        Bundle.objects.update(percent=20)
        self.assertFalse(services.order_still_payable(order))

    def test_button_follows_admin_switch(self):
        shop = SiteSettings.load()
        link = f'href="{reverse("bundles")}"'
        page = self.client.get("/")
        self.assertContains(page, 'href="#categories"')
        self.assertNotContains(page, link)
        shop.show_bundles = True
        shop.save()
        page = self.client.get("/")
        self.assertContains(page, link)
        self.assertNotContains(page, 'href="#categories"')

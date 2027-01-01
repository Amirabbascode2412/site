from django.core.exceptions import ValidationError
from django.test import TestCase

from core import services
from core.models import Address, CartItem, Category, Invoice, Payment, Product, SiteSettings, User


class InvoiceSnapshotTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user_by_phone("09121112233", "آرمان", "آزادی")
        category = Category.objects.create(name="خانه")
        product = Product.objects.create(category=category, name="ظرف نمونه", price=125000)
        cart = services.cart_for(self.user)
        CartItem.objects.create(cart=cart, product=product, quantity=2)
        address = Address.objects.create(
            user=self.user, province="یزد", city="یزد", street="خیابان نمونه",
            plate="۱۲", postal_code="1234567890",
        )
        self.order = services.create_order(self.user, cart, address)
        Payment.objects.create(order=self.order, authority="AUTH-TEST", amount=self.order.total)
        services.mark_order_paid(self.order, "AUTH-TEST", "REF-TEST-123")
        self.invoice = Invoice.objects.get(order=self.order)

    def test_invoice_keeps_snapshot_when_shop_settings_change(self):
        original_seller = self.invoice.snapshot["seller"]["name"]
        shop = SiteSettings.load()
        shop.shop_name = "نام جدید فروشگاه"
        shop.save()
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.snapshot["seller"]["name"], original_seller)
        self.assertTrue(self.invoice.integrity_valid)

    def test_invoice_snapshot_cannot_be_changed_through_model_save(self):
        self.invoice.snapshot["grand_total_toman"] = 1
        with self.assertRaises(ValidationError):
            self.invoice.save()

    def test_snapshot_contains_order_lines_and_payment_reference(self):
        self.assertEqual(self.invoice.snapshot["items"][0]["quantity"], 2)
        self.assertEqual(self.invoice.snapshot["payment"]["reference_id"], "REF-TEST-123")
        self.assertEqual(self.invoice.snapshot["grand_total_toman"], self.order.total)

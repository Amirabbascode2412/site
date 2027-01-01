from django.test import TestCase
from django.urls import reverse

from core import services
from core.models import Address, CartItem, Category, Order, Payment, Product, ReturnRequest, User


class OrderTrackingRequestTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user_by_phone("09121112233", "آرمان", "آزادی")
        self.user.set_password("Test-password-123!")
        self.user.save(update_fields=["password"])
        category = Category.objects.create(name="خانه")
        product = Product.objects.create(category=category, name="ظرف نمونه", price=125000)
        cart = services.cart_for(self.user)
        CartItem.objects.create(cart=cart, product=product, quantity=1)
        address = Address.objects.create(
            user=self.user, province="یزد", city="یزد", street="خیابان نمونه",
            plate="۱۲", postal_code="1234567890",
        )
        self.order = services.create_order(self.user, cart, address)
        self.client.force_login(self.user)
        self.url = reverse("order_tracking", kwargs={"number": self.order.number})

    def test_complaint_can_be_submitted_for_pending_order(self):
        response = self.client.post(self.url, {
            "kind": "complaint", "subject": "پیگیری پرداخت",
            "description": "لطفاً وضعیت پرداخت سفارش بررسی شود.",
        })
        self.assertRedirects(response, self.url)
        self.assertTrue(ReturnRequest.objects.filter(order=self.order, kind="complaint").exists())

    def test_return_is_not_allowed_before_payment(self):
        response = self.client.post(self.url, {
            "kind": "return", "subject": "مرجوعی کالا",
            "description": "درخواست مرجوع کردن کالای سفارش را دارم.",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(ReturnRequest.objects.filter(order=self.order, kind="return").exists())
        self.assertContains(response, "درخواست مرجوعی پس از پرداخت")

    def test_duplicate_active_request_is_rejected(self):
        ReturnRequest.objects.create(
            order=self.order, user=self.user, kind="complaint",
            subject="درخواست قبلی", description="شرح درخواست قبلی برای تست.",
        )
        response = self.client.post(self.url, {
            "kind": "complaint", "subject": "درخواست جدید",
            "description": "شرح درخواست تکراری برای تست.",
        })
        self.assertEqual(ReturnRequest.objects.filter(order=self.order, kind="complaint").count(), 1)
        self.assertContains(response, "در حال پیگیری است")

    def test_another_customer_cannot_open_order_tracking(self):
        other = User.objects.create_user_by_phone("09123334455", "کاربر", "دیگر")
        self.client.force_login(other)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 404)

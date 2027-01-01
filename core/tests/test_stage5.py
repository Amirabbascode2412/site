from django.test import TestCase, override_settings
from django.core.management import call_command
from django.contrib.auth import authenticate
from django.test.client import RequestFactory

from core.admin import AdminPhoneLoginForm
from core.models import AdminAuditLog, Order, OrderStatusHistory, ReturnRequest, User
from core.crypto import keyed_hash


class AdminCreationAndLoginTests(TestCase):
    @override_settings(ADMIN_2FA_REQUIRED=False)
    def test_create_admin_command_and_phone_login(self):
        call_command("create_admin", phone="09120000000", password="Test-Admin-Password-123!", verbosity=0)
        user = User.objects.get(phone_hash=keyed_hash("09120000000"))
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.check_password("Test-Admin-Password-123!"))
        request = RequestFactory().post("/admin/login/")
        form = AdminPhoneLoginForm(data={"username": "09120000000", "password": "Test-Admin-Password-123!"}, request=request)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.get_user().pk, user.pk)


    def test_user_manager_create_superuser_sets_required_flags(self):
        user = User.objects.create_superuser(
            phone="09121112233", password="Another-Strong-Admin-123!"
        )
        self.assertTrue(user.is_active)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.check_password("Another-Strong-Admin-123!"))
        self.assertTrue(authenticate(phone_hash=user.phone_hash, password="Another-Strong-Admin-123!"))

    def test_create_admin_rejects_short_password(self):
        from django.core.management.base import CommandError
        with self.assertRaises(CommandError):
            call_command("create_admin", phone="09120000000", password="short", verbosity=0)


class StageFiveModelTests(TestCase):
    def test_stage_five_models_are_available(self):
        self.assertTrue(OrderStatusHistory._meta.managed)
        self.assertTrue(ReturnRequest._meta.managed)
        self.assertTrue(AdminAuditLog._meta.managed)

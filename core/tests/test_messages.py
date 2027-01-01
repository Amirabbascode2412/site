from django.test import TestCase
from django.urls import reverse

from core.models import SupportMessage, User


class MyMessagesTests(TestCase):
    def test_user_sees_only_own_messages_and_reply(self):
        owner = User.objects.create_user_by_phone("09121111111", "علی", "رضایی")
        other = User.objects.create_user_by_phone("09122222222", "رضا", "کریمی")
        SupportMessage.objects.create(user=owner, name="علی", phone="09121111111", subject="ارسال",
                                      body="کی می‌رسد؟", reply="فردا ارسال می‌شود")
        SupportMessage.objects.create(user=other, name="رضا", phone="09122222222", subject="محرمانه", body="x")
        self.client.force_login(owner, backend="django.contrib.auth.backends.ModelBackend")
        page = self.client.get(reverse("account"))
        self.assertContains(page, "فردا ارسال می‌شود")
        self.assertNotContains(page, "محرمانه")

"""ساخت یا بازیابی مدیر پنل با شماره موبایل و رمز عبور."""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from core import totp
from core.crypto import keyed_hash
from core.models import User
from core.utils import normalize_phone


class Command(BaseCommand):
    help = "ساخت یا ارتقای یک کاربر به مدیر کامل"

    def add_arguments(self, parser):
        parser.add_argument("--phone", required=True, help="شماره موبایل، مانند 09120000000")
        parser.add_argument("--password", required=True, help="رمز عبور حداقل ۱۲ کاراکتری")
        parser.add_argument("--first-name", default="مدیر")
        parser.add_argument("--last-name", default="سایت")
        parser.add_argument("--staff-only", action="store_true", help="کارمند بدون دسترسی superuser")
        parser.add_argument("--reset-2fa", action="store_true", help="ساخت کلید دومرحله‌ای تازه")

    @transaction.atomic
    def handle(self, *args, **options):
        phone = normalize_phone(options["phone"])
        password = options["password"]
        if not phone:
            raise CommandError("شماره موبایل معتبر نیست؛ نمونه: 09120000000")
        if len(password) < 12:
            raise CommandError("رمز مدیر باید حداقل ۱۲ کاراکتر باشد")

        user = User.objects.select_for_update().filter(phone_hash=keyed_hash(phone)).first()
        try:
            validate_password(password, user=user)
        except ValidationError as exc:
            raise CommandError("رمز عبور پذیرفته نشد: " + "؛ ".join(exc.messages))
        created = user is None
        if created:
            user = User.objects.create_user_by_phone(phone, options["first_name"], options["last_name"])
        # اگر حساب قبلاً غیرفعال/حذف نرم شده باشد، فقط با اجرای صریح این دستور احیا می‌شود.
        user.is_active = True
        user.deleted_at = None
        user.phone = phone
        user.is_staff = True
        user.is_superuser = not options["staff_only"]
        user.set_password(password)

        new_2fa = options["reset_2fa"] or (settings.ADMIN_2FA_REQUIRED and not user.totp_secret)
        if new_2fa:
            user.totp_secret = totp.new_secret()
            user.totp_last_step = 0
        user.save()

        if new_2fa:
            self.stdout.write("کلید دومرحله‌ای را در برنامه Authenticator با روش ورود دستی و نوع زمان‌دار وارد کنید:")
            self.stdout.write(user.totp_secret)
        verb = "ساخته شد" if created else "به‌روزرسانی شد"
        self.stdout.write(self.style.SUCCESS(f"حساب مدیر {verb}. ورود با شماره موبایل و رمز انجام می‌شود."))
        if settings.ADMIN_2FA_REQUIRED:
            self.stdout.write("ورود دومرحله‌ای فعال است؛ کد برنامه Authenticator نیز لازم است.")

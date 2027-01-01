"""
بازیابی بکاپ کامل. همه داده‌های فعلی دیتابیس جایگزین می‌شود.
python manage.py restore_backup FILE --yes [--key کلید_سیستمی_که_بکاپ_را_ساخته]
"""
import io
import json
import tarfile
import tempfile
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.contrib.auth.models import Permission
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.crypto import keyed_hash
from core.models import User


class Command(BaseCommand):
    help = "بازیابی بکاپ کامل"

    def add_arguments(self, parser):
        parser.add_argument("file")
        parser.add_argument("--key", help="اگر بکاپ روی سیستم دیگری با کلید دیگر ساخته شده")
        parser.add_argument("--yes", action="store_true", help="تأیید پاک شدن داده‌های فعلی")

    def handle(self, *args, **options):
        if not options.get("yes"):
            raise CommandError("داده‌های فعلی پاک می‌شوند؛ برای تأیید --yes را اضافه کنید.")
        key = options.get("key") or settings.FIELD_ENCRYPTION_KEY
        try:
            raw = Fernet(key.encode()).decrypt(Path(options["file"]).read_bytes())
        except (InvalidToken, ValueError):
            raise CommandError("کلید نادرست است یا فایل خراب شده است.")
        media = Path(settings.MEDIA_ROOT).resolve()
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive, tempfile.TemporaryDirectory() as tmp:
            records = json.load(archive.extractfile("database.json"))
            with transaction.atomic():
                call_command("flush", interactive=False, verbosity=0)
                ids = {f"{p.content_type.app_label}.{p.codename}": p.pk
                       for p in Permission.objects.select_related("content_type")}
                for record in records:
                    for field in ("user_permissions", "permissions"):
                        if record["fields"].get(field):
                            record["fields"][field] = [ids[n] for n in record["fields"][field] if n in ids]
                fixture = Path(tmp) / "data.json"
                fixture.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")
                call_command("loaddata", str(fixture), verbosity=0)
                # هش شماره به کلید وابسته است و باید با کلید این سرور دوباره ساخته شود
                for user in User.objects.all():
                    if user.phone:
                        User.objects.filter(pk=user.pk).update(phone_hash=keyed_hash(user.phone))
            for member in archive.getmembers():
                if member.isfile() and member.name.startswith("media/"):
                    target = (media / member.name[len("media/"):]).resolve()
                    if media not in target.parents:  # مسیر خارج از پوشه عکس‌ها پذیرفته نمی‌شود
                        continue
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(archive.extractfile(member).read())
        self.stdout.write(self.style.SUCCESS("بازیابی کامل شد."))

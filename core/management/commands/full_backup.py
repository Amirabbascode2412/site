"""بکاپ کامل و رمزنگاری‌شده از دیتابیس و عکس‌ها. اجرا: python manage.py full_backup"""
import io
import json
import tarfile
from datetime import datetime
from pathlib import Path

from cryptography.fernet import Fernet
from django.conf import settings
from django.contrib.auth.models import Permission
from django.core.management import call_command
from django.core.management.base import BaseCommand

EXCLUDE = ["contenttypes", "auth.permission", "sessions", "admin.logentry", "axes", "core.otpcode"]
PERMISSION_FIELDS = ("user_permissions", "permissions")


def database_json():
    output = io.StringIO()
    call_command("dumpdata", exclude=EXCLUDE, stdout=output)
    records = json.loads(output.getvalue())
    # شماره مجوزها در هر دیتابیس فرق دارد، پس با نام ذخیره می‌شوند
    names = {p.pk: f"{p.content_type.app_label}.{p.codename}" for p in Permission.objects.select_related("content_type")}
    for record in records:
        for field in PERMISSION_FIELDS:
            if record["fields"].get(field):
                record["fields"][field] = [names[pk] for pk in record["fields"][field]]
    return json.dumps(records, ensure_ascii=False).encode("utf-8")


class Command(BaseCommand):
    help = "بکاپ کامل رمزنگاری‌شده (دیتابیس و عکس‌ها)"

    def handle(self, *args, **options):
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
            data = database_json()
            info = tarfile.TarInfo("database.json")
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
            media = Path(settings.MEDIA_ROOT)
            for path in sorted(media.rglob("*")):
                if path.is_file():
                    archive.add(path, f"media/{path.relative_to(media).as_posix()}")
        folder = Path(settings.BACKUP_DIR)
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"full-{datetime.now():%Y%m%d-%H%M%S}.bin"
        target.write_bytes(Fernet(settings.FIELD_ENCRYPTION_KEY.encode()).encrypt(buffer.getvalue()))
        try:
            from core.models import AdminAuditLog
            AdminAuditLog.objects.create(action="backup.created", object_type="Backup", object_id=target.name,
                                         details={"size_bytes": target.stat().st_size})
        except Exception:
            # شکست ثبت گزارش نباید بکاپ موفق را حذف کند؛ خروجی بکاپ همچنان گزارش می‌شود.
            self.stderr.write("هشدار: ثبت رویداد بکاپ در گزارش فعالیت ناموفق بود.")
        for old in sorted(folder.glob("full-*.bin"), reverse=True)[settings.BACKUP_KEEP:]:
            old.unlink()
        self.stdout.write(self.style.SUCCESS(f"بکاپ کامل ساخته شد: {target}"))

"""ورود گروهی کالاها از CSV یا XLSX از خط فرمان. بدون --apply فقط بررسی می‌کند."""
from django.core.management.base import BaseCommand, CommandError

from core import import_rules, services


class Command(BaseCommand):
    help = "ورود گروهی کالاها از فایل CSV یا XLSX (با --apply ذخیره می‌شود)"

    def add_arguments(self, parser):
        parser.add_argument("path", help="مسیر فایل .csv یا .xlsx")
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **options):
        path = options["path"]
        try:
            with open(path, "rb") as f:
                data = f.read()
        except FileNotFoundError:
            raise CommandError("فایل پیدا نشد")
        if len(data) > import_rules.MAX_FILE_BYTES:
            raise CommandError("حجم فایل بیش از ۲ مگابایت است")
        try:
            rows = import_rules.parse_xlsx(data) if path.lower().endswith(".xlsx") else import_rules.parse_csv(data)
        except (ValueError, UnicodeDecodeError) as exc:
            raise CommandError(f"فایل خوانده نشد: {exc}")
        items, errors = import_rules.validate_rows(rows)
        if errors:
            for message in errors:
                self.stdout.write(self.style.WARNING(message))
            raise CommandError(f"{len(errors)} خطا؛ چیزی ذخیره نشد.")
        self.stdout.write(f"{len(items)} کالا آماده ورود است.")
        if not options["apply"]:
            self.stdout.write(self.style.SUCCESS("پیش‌نمایش انجام شد. برای ذخیره --apply بزنید."))
            return
        try:
            count = services.save_products(items)
        except ValueError as exc:
            raise CommandError(str(exc))
        self.stdout.write(self.style.SUCCESS(f"{count} کالا ثبت شد."))

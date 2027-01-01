"""
پاک‌سازی و یکدست‌سازی اطلاعات کالاها.
- بدون --apply فقط پیش‌نمایش نشان می‌دهد (امن).
- با --apply تغییرات ذخیره می‌شوند.
کارها: حذف فاصله‌های اضافی، یکسان‌سازی حروف فارسی، استخراج هشتگ از توضیحات،
و گزارش مشکلات (بدون تصویر، قیمت صفر، نام تکراری در یک دسته).
"""
from collections import Counter

from django.core.management.base import BaseCommand

from core.models import Product
from core.search import extract_hashtags, parse_tag_field
from core.validators import normalize_text


def build_hashtags(*sources):
    tags = []
    for source in sources:
        for tag in source:
            if tag and tag not in tags:
                tags.append(tag)
    return " ".join("#" + t.replace(" ", "_") for t in tags)[:300]


class Command(BaseCommand):
    help = "پاک‌سازی اطلاعات کالاها (پیش‌نمایش پیش‌فرض؛ با --apply اعمال می‌شود)"

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="تغییرات را واقعاً ذخیره کن")

    def handle(self, *args, **options):
        apply = options["apply"]
        products = list(Product.objects.select_related("category"))
        changed = 0
        problems = []

        for product in products:
            updates = {}
            name = normalize_text(product.name)
            description = (product.description or "").strip()
            if not name:
                problems.append(f"کالای #{product.pk}: نام خالی است")
            if name != product.name:
                updates["name"] = name
            if description != product.description:
                updates["description"] = description
            hashtags = build_hashtags(parse_tag_field(product.hashtags), extract_hashtags(description))
            if hashtags != product.hashtags:
                updates["hashtags"] = hashtags

            if not product.image:
                problems.append(f"«{name or product.pk}»: تصویر ندارد")
            if product.price <= 0:
                problems.append(f"«{name or product.pk}»: قیمت صفر یا نامعتبر است")

            if updates:
                changed += 1
                self.stdout.write(f"- «{product.name}» → " + ", ".join(
                    f"{k}: {v[:40]!r}" for k, v in updates.items()))
                if apply:
                    for key, value in updates.items():
                        setattr(product, key, value)
                    product.save()

        dupes = Counter((p.category_id, normalize_text(p.name)) for p in products)
        for (category_id, name), count in dupes.items():
            if count > 1:
                problems.append(f"نام تکراری در یک دسته: «{name}» ({count} بار)")

        mode = "اعمال شد" if apply else "پیش‌نمایش (چیزی ذخیره نشد؛ برای ذخیره --apply بزنید)"
        self.stdout.write(self.style.SUCCESS(f"{mode}: {changed} کالا نیاز به تغییر داشت از {len(products)}"))
        for problem in problems:
            self.stdout.write(self.style.WARNING(f"⚠ {problem}"))

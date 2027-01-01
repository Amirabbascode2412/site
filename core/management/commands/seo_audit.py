from collections import Counter

from django.core.management.base import BaseCommand

from core.models import Category, Product, SiteSettings


class Command(BaseCommand):
    help = "صفحات کم‌محتوا و تکراری را فهرست می‌کند (چیزی را تغییر نمی‌دهد)."

    def handle(self, *args, **options):
        products = list(Product.objects.filter(is_active=True))
        names = Counter(p.name.strip() for p in products)
        texts = Counter(p.description.strip() for p in products if p.description.strip())
        for p in products:
            problems = []
            if len(p.description.strip()) < 150:
                problems.append("توضیح کوتاه")
            if names[p.name.strip()] > 1:
                problems.append("نام تکراری")
            if texts[p.description.strip()] > 1:
                problems.append("توضیح تکراری")
            if not p.image:
                problems.append("بدون عکس")
            if problems:
                self.stdout.write(f"/product/{p.slug}/ : {'، '.join(problems)}")
        for c in Category.objects.exclude(products__is_active=True):
            self.stdout.write(f"/category/{c.slug}/ : دسته خالی (noindex)")
        shop = SiteSettings.load()
        for field in ("about", "purchase_rules", "shipping_rules", "google_verification"):
            if not getattr(shop, field):
                self.stdout.write(f"تنظیمات: «{SiteSettings._meta.get_field(field).verbose_name}» خالی است")

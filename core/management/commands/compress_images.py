"""کم‌حجم کردن عکس‌هایی که قبلاً آپلود شده‌اند. اجرا: python manage.py compress_images"""
import uuid

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from PIL import Image

from core.models import Product, ProductImage
from core.utils import MAX_SIDE, TARGET_BYTES, compress_image


class Command(BaseCommand):
    help = "عکس‌های بزرگ کالاها را کم‌حجم می‌کند."

    def handle(self, *args, **options):
        done = 0
        for model in (Product, ProductImage):
            for obj in model.objects.exclude(image="").exclude(image=None).iterator():
                storage, old = obj.image.storage, obj.image.name
                try:
                    with storage.open(old) as source:
                        image = Image.open(source)
                        if storage.size(old) <= TARGET_BYTES and max(image.size) <= MAX_SIDE:
                            continue
                        data = compress_image(image)
                except (OSError, Image.DecompressionBombError) as exc:
                    self.stderr.write(f"رد شد: {old} ({exc})")
                    continue
                folder = old.rsplit("/", 1)[0]
                new = storage.save(f"{folder}/{uuid.uuid4().hex}.jpg", ContentFile(data))
                model.objects.filter(pk=obj.pk).update(image=new)
                if not Product.objects.filter(image=old).exists() and not ProductImage.objects.filter(image=old).exists():
                    storage.delete(old)
                done += 1
        self.stdout.write(self.style.SUCCESS(f"{done} عکس کم‌حجم شد."))

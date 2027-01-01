"""افزودن هشتگ‌های دستی برای بهتر شدن جستجوی کالا."""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0003_contact_email"),
    ]

    operations = [
        migrations.AddField(
            model_name="product",
            name="hashtags",
            field=models.CharField(blank=True, default="", help_text="مثلاً #یخچال #سفید؛ برای جستجو بهتر است کلیدواژه‌های مرتبط را اینجا بنویسید", max_length=300, verbose_name="هشتگ‌های اضافی"),
        ),
        migrations.AlterField(
            model_name="product",
            name="description",
            field=models.TextField(blank=True, help_text="هشتگ‌های داخل توضیحات با # خوانده و جستجو می‌شوند", verbose_name="توضیحات (کپشن)"),
        ),
    ]

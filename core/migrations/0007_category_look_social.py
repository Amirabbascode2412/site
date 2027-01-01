import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0006_product_discount")]

    operations = [
        migrations.AddField(
            model_name="category",
            name="icon",
            field=models.ImageField(
                blank=True,
                help_text="اگر خالی باشد یک آیکن ساده روی رنگ دسته نشان داده می‌شود.",
                upload_to="categories/",
                verbose_name="لوگوی دسته",
            ),
        ),
        migrations.AddField(
            model_name="category",
            name="color",
            field=models.CharField(
                default="#2f7bff",
                max_length=7,
                validators=[django.core.validators.RegexValidator("^#[0-9a-fA-F]{6}$", "رنگ را به شکل #2f7bff وارد کنید.")],
                verbose_name="رنگ دسته",
            ),
        ),
        migrations.AddField(
            model_name="sitesettings",
            name="telegram_url",
            field=models.URLField(blank=True, help_text="مثلاً https://t.me/نام_کانال", verbose_name="لینک تلگرام"),
        ),
        migrations.AddField(
            model_name="sitesettings",
            name="whatsapp_url",
            field=models.URLField(blank=True, help_text="مثلاً https://wa.me/989121234567", verbose_name="لینک واتساپ"),
        ),
    ]

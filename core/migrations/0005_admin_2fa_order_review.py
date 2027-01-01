from django.db import migrations, models

import core.models


class Migration(migrations.Migration):
    dependencies = [("core", "0004_product_hashtags")]

    operations = [
        migrations.AddField(
            model_name="user",
            name="totp_secret",
            field=core.models.EncryptedTextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="user",
            name="totp_last_step",
            field=models.PositiveBigIntegerField(default=0),
        ),
        migrations.AddField(
            model_name="order",
            name="needs_review",
            field=models.BooleanField(default=False, verbose_name="نیاز به بررسی (تغییر قیمت یا موجودی)"),
        ),
    ]

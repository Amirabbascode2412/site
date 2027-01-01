"""افزودن ایمیل به کاربر و سفارش برای ارتباط فروشنده و خریدار."""
from django.db import migrations

import core.models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0002_sitesettings_social_and_content"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="email",
            field=core.models.EncryptedTextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="order",
            name="email",
            field=core.models.EncryptedTextField(blank=True, default=""),
        ),
    ]

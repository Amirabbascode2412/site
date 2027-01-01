import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0005_admin_2fa_order_review")]

    operations = [
        migrations.AddField(
            model_name="product",
            name="discount_percent",
            field=models.PositiveSmallIntegerField(
                default=0,
                help_text="صفر یعنی بدون تخفیف (حداکثر ۹۰)",
                validators=[django.core.validators.MaxValueValidator(90)],
                verbose_name="درصد تخفیف",
            ),
        ),
    ]

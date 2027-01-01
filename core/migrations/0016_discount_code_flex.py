from django.db import migrations, models
import django.core.validators


def copy_product_to_m2m(apps, schema_editor):
    DiscountCode = apps.get_model("core", "DiscountCode")
    for row in DiscountCode.objects.exclude(product_id=None).iterator():
        row.products.add(row.product_id)


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0015_stage5_operations"),
    ]

    operations = [
        migrations.AlterField(
            model_name="discountcode",
            name="percent",
            field=models.PositiveSmallIntegerField(
                help_text="از ۱ تا ۱۰۰؛ ۱۰۰ یعنی رایگان برای کالاهای مشمول",
                validators=[
                    django.core.validators.MinValueValidator(1),
                    django.core.validators.MaxValueValidator(100),
                ],
                verbose_name="درصد تخفیف",
            ),
        ),
        migrations.AddField(
            model_name="discountcode",
            name="max_amount",
            field=models.PositiveIntegerField(
                blank=True,
                help_text="اگر پر شود، مبلغ تخفیف از این عدد بیشتر نمی‌شود. خالی = بدون سقف.",
                null=True,
                verbose_name="سقف مبلغ تخفیف (تومان)",
            ),
        ),
        migrations.AddField(
            model_name="discountcode",
            name="products",
            field=models.ManyToManyField(
                blank=True,
                help_text="خالی = همه کالاها (یا همان یک کالای فیلد قدیمی). چند کالا را می‌توانید انتخاب کنید.",
                related_name="discount_codes",
                to="core.product",
                verbose_name="کالاهای مشمول",
            ),
        ),
        migrations.AlterField(
            model_name="discountcode",
            name="product",
            field=models.ForeignKey(
                blank=True,
                help_text="ترجیحاً از فیلد «کالاهای مشمول» استفاده کنید. خالی = همه (اگر لیست کالا هم خالی باشد).",
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                to="core.product",
                verbose_name="فقط برای یک کالا (قدیمی)",
            ),
        ),
        migrations.RunPython(copy_product_to_m2m, migrations.RunPython.noop),
    ]

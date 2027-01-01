from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0016_discount_code_flex"),
    ]

    operations = [
        migrations.DeleteModel(name="InvoiceAdjustment"),
    ]

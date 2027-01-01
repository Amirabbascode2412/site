# Generated for immutable invoice snapshots and seller identity fields.
import hashlib
import hmac
import json

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
from django.utils import timezone


def backfill_invoice_snapshots(apps, schema_editor):
    Invoice = apps.get_model("core", "Invoice")
    SiteSettings = apps.get_model("core", "SiteSettings")
    Payment = apps.get_model("core", "Payment")
    shop = SiteSettings.objects.filter(pk=1).first()
    for invoice in Invoice.objects.select_related("order").all().iterator():
        if invoice.snapshot:
            continue
        order = invoice.order
        payment = Payment.objects.filter(order_id=order.pk, status="success").order_by("created_at").last()
        lines = []
        for item in order.items.all().order_by("pk"):
            lines.append({
                "name": item.product_name,
                "quantity": item.quantity,
                "unit_price_toman": item.unit_price,
                "line_total_toman": item.unit_price * item.quantity,
            })
        payload = {
            "schema": 1,
            "invoice_number": invoice.number,
            "order_number": order.number,
            "issued_at": invoice.issued_at.isoformat() if invoice.issued_at else timezone.now().isoformat(),
            "currency": "تومان",
            "seller": {
                "name": getattr(shop, "shop_name", "") if shop else "",
                "phone": getattr(shop, "phone", "") if shop else "",
                "address": getattr(shop, "address", "") if shop else "",
                "national_id": getattr(shop, "seller_national_id", "") if shop else "",
                "economic_code": getattr(shop, "seller_economic_code", "") if shop else "",
                "registration_number": getattr(shop, "seller_registration_number", "") if shop else "",
                "postal_code": getattr(shop, "seller_postal_code", "") if shop else "",
            },
            "buyer": {
                "name": str(order.recipient_name), "phone": str(order.phone), "email": str(order.email),
                "province": str(order.province), "city": str(order.city), "street": str(order.street),
                "plate": str(order.plate), "postal_code": str(order.postal_code),
            },
            "items": lines,
            "items_total_toman": order.items_total,
            "discount_toman": order.discount_amount,
            "discount_code": order.discount_code,
            "discount_description": order.discount_reason,
            "shipping_toman": order.shipping_cost,
            "grand_total_toman": order.total,
            "payment": {
                "status": "موفق" if payment else "ثبت نشده",
                "reference_id": payment.ref_id if payment else "",
                "paid_at": payment.paid_at.isoformat() if payment and payment.paid_at else "",
                "method": "درگاه پرداخت آنلاین" if payment else "نامشخص",
            },
            "tax_document_status": "سند داخلی فروشگاه؛ وضعیت و شناسه مالیاتی فروشنده در سامانه مؤدیان از این سامانه احراز نشده است",
        }
        raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        signature = hmac.new(settings.SECRET_KEY.encode("utf-8"), raw.encode("utf-8"), hashlib.sha256).hexdigest()
        Invoice.objects.filter(pk=invoice.pk).update(snapshot=payload, integrity_hash=signature)


class Migration(migrations.Migration):
    dependencies = [("core", "0013_show_bundles")]

    operations = [
        migrations.AddField(
            model_name="sitesettings", name="seller_national_id",
            field=models.CharField(blank=True, max_length=20, verbose_name="شناسه ملی / کد ملی فروشنده"),
        ),
        migrations.AddField(
            model_name="sitesettings", name="seller_economic_code",
            field=models.CharField(blank=True, max_length=20, verbose_name="شماره اقتصادی"),
        ),
        migrations.AddField(
            model_name="sitesettings", name="seller_registration_number",
            field=models.CharField(blank=True, max_length=40, verbose_name="شماره ثبت / پروانه کسب"),
        ),
        migrations.AddField(
            model_name="sitesettings", name="seller_postal_code",
            field=models.CharField(blank=True, max_length=10, verbose_name="کد پستی فروشگاه"),
        ),
        migrations.AddField(
            model_name="payment", name="paid_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="زمان تأیید پرداخت"),
        ),
        migrations.AlterField(
            model_name="invoice", name="order",
            field=models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="invoice", to="core.order"),
        ),
        migrations.AddField(model_name="invoice", name="snapshot", field=models.JSONField(default=dict, editable=False)),
        migrations.AddField(model_name="invoice", name="integrity_hash", field=models.CharField(blank=True, editable=False, max_length=64)),
        migrations.AlterField(model_name="invoice", name="number", field=models.CharField(editable=False, max_length=32, unique=True)),
        migrations.AlterModelOptions(
            name="invoice", options={"ordering": ["-issued_at"], "verbose_name": "فاکتور", "verbose_name_plural": "فاکتورها"},
        ),
        migrations.RunPython(backfill_invoice_snapshots, migrations.RunPython.noop),
    ]

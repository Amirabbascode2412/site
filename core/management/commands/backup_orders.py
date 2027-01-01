"""
بکاپ ماهانه فیش‌ها (پرداخت‌های موفق) و فاکتورها.
داده‌ها به‌صورت JSON خوانا سریالایز و سپس با Fernet رمزنگاری می‌شوند.
فقط BACKUP_KEEP نسخه آخر نگه داشته می‌شود. اجرا با زمان‌بندی ماهانه (در deploy/ توضیح داده شده).
"""
import json
from datetime import datetime
from pathlib import Path

from cryptography.fernet import Fernet
from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import Invoice, Payment


def _money(value):
    return int(value) if value is not None else 0


class Command(BaseCommand):
    help = "بکاپ رمزنگاری‌شده از فیش‌ها و فاکتورها"

    def handle(self, *args, **options):
        data = {"created_at": timezone.now().isoformat(), "receipts": [], "invoices": []}
        # فیش‌ها: فقط پرداخت‌های موفق
        for payment in Payment.objects.filter(status=Payment.Status.SUCCESS).select_related("order"):
            data["receipts"].append({
                "order": payment.order.number, "ref_id": payment.ref_id, "authority": payment.authority,
                "amount": payment.amount, "created_at": payment.created_at.isoformat(),
            })
        for invoice in Invoice.objects.select_related("order").prefetch_related("order__items"):
            order = invoice.order
            data["invoices"].append({
                "number": invoice.number, "order": order.number, "issued_at": invoice.issued_at.isoformat(),
                "customer": {
                    "name": order.recipient_name, "phone": order.phone,
                    "address": {
                        "province": order.province, "city": order.city, "street": order.street,
                        "plate": order.plate, "postal_code": order.postal_code,
                    },
                },
                "items_total": _money(order.items_total),
                "shipping_cost": _money(order.shipping_cost),
                "total": _money(order.total),
                "items": [
                    {"name": i.product_name, "unit_price": i.unit_price, "quantity": i.quantity}
                    for i in order.items.all()
                ],
            })

        payload = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        token = Fernet(settings.FIELD_ENCRYPTION_KEY.encode()).encrypt(payload)

        backup_dir = Path(settings.BACKUP_DIR)
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        path = backup_dir / f"orders-{stamp}.bin"
        path.write_bytes(token)

        self._prune(backup_dir)
        self.stdout.write(self.style.SUCCESS(f"بکاپ ساخته شد: {path} ({len(data['invoices'])} فاکتور، {len(data['receipts'])} فیش)"))

    def _prune(self, backup_dir):
        files = sorted(backup_dir.glob("orders-*.bin"), key=lambda p: p.stat().st_mtime, reverse=True)
        for old in files[settings.BACKUP_KEEP:]:
            old.unlink()

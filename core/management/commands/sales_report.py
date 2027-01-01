"""گزارش فروش تجمیعی روزانه/ماهانه/سالانه در خروجی CSV."""
import csv
import sys
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Count, Sum
from django.db.models.functions import TruncDate, TruncMonth, TruncYear
from core.models import Order


class Command(BaseCommand):
    help = "گزارش فروش تأییدشده روزانه، ماهانه یا سالانه"

    def add_arguments(self, parser):
        parser.add_argument("--period", choices=("daily", "monthly", "yearly"), default="monthly")
        parser.add_argument("--output", default="-", help="مسیر CSV یا - برای خروجی استاندارد")

    def handle(self, *args, **options):
        period = options["period"]
        trunc = {"daily": TruncDate, "monthly": TruncMonth, "yearly": TruncYear}[period]
        rows = (Order.objects.filter(status__in=[Order.Status.PAID, Order.Status.PREPARING, Order.Status.SHIPPED])
                .annotate(period=trunc("created_at"))
                .values("period").annotate(order_count=Count("pk"), sales_total=Sum("total"))
                .order_by("period"))
        if options["output"] == "-":
            target = self.stdout
        else:
            target = open(options["output"], "w", encoding="utf-8-sig", newline="")
        try:
            writer = csv.writer(target)
            writer.writerow(["period", "orders", "sales_toman"])
            for row in rows:
                writer.writerow([row["period"].isoformat(), row["order_count"], row["sales_total"] or 0])
        finally:
            if options["output"] != "-":
                target.close()

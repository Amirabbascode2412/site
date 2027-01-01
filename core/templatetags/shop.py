from django import template
from django.db.models import Sum
from django.utils import timezone

from core.jalali import format_jalali
from core.models import Comment, Order, Product, SupportMessage

register = template.Library()


@register.filter
def jalali(value, arg="datetime"):
    """
    نمایش تاریخ شمسی با ساعت ایران.
    استفاده: {{ obj.created_at|jalali }} یا {{ obj.created_at|jalali:"date" }}
    arg: "datetime" (پیش‌فرض) | "date" | "time"
    """
    if not value:
        return ""
    local = timezone.localtime(value)
    if arg == "time":
        return f"{local.hour:02d}:{local.minute:02d}"
    if arg == "date":
        return format_jalali(local, with_time=False)
    return format_jalali(local, with_time=True)


@register.simple_tag
def dashboard():
    paid = Order.objects.filter(status__in=["paid", "preparing", "shipped"])
    return {
        "sales": paid.aggregate(n=Sum("total"))["n"] or 0,
        "to_ship": paid.exclude(status="shipped").count(),
        "comments": Comment.objects.filter(is_approved=False).count(),
        "messages": SupportMessage.objects.filter(is_answered=False).count(),
        "out": Product.objects.filter(in_stock=False).count(),
        "recent": Order.objects.order_by("-created_at")[:6],
    }

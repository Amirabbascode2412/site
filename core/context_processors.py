"""متغیرهای سراسری قالب: تنظیمات فروشگاه و تعداد آیتم‌های سبد."""
from django.conf import settings
from django.core.cache import cache
from django.db.models import Sum

from .models import Cart, CartItem, Category, SiteSettings


def site_settings(request):
    cart_count = 0
    if request.user.is_authenticated:
        # یک aggregate به‌جای لود همه ردیف‌های سبد
        cart_id = Cart.objects.filter(user=request.user).values_list("pk", flat=True).first()
        if cart_id:
            cart_count = CartItem.objects.filter(cart_id=cart_id).aggregate(n=Sum("quantity"))["n"] or 0

    menu_categories = cache.get("menu_categories")
    if menu_categories is None:
        menu_categories = list(Category.objects.order_by("order", "name"))
        cache.set("menu_categories", menu_categories, 120)

    shop = cache.get("shop_settings")
    if shop is None:
        shop = SiteSettings.load()
        cache.set("shop_settings", shop, 60)

    canonical = settings.SITE_URL.rstrip("/") + request.path
    page = request.GET.get("page", "")
    if page.isdecimal() and page != "1":
        canonical += f"?page={page}"
    return {
        "canonical_url": canonical,
        "shop": shop,
        "cart_count": cart_count,
        "menu_categories": menu_categories,
    }

"""سئو: نقشه سایت، robots.txt و اطلاعات ساختاریافته کالا و فروشگاه."""
import json
from xml.sax.saxutils import escape

from django.conf import settings
from django.http import HttpResponse
from django.urls import reverse
from django.utils.safestring import mark_safe

from .models import Bundle, Category, Product, SiteSettings


def absolute(path):
    return settings.SITE_URL.rstrip("/") + path


def _ld(data):
    """JSON امن برای داخل تگ script."""
    text = json.dumps(data, ensure_ascii=False)
    return mark_safe(text.replace("<", "\u003c").replace(">", "\u003e").replace("&", "\u0026"))


def product_json_ld(product):
    data = {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": product.name,
        "description": (product.description or product.name)[:500],
        "category": product.category.name,
        "url": absolute(reverse("product_detail", args=[product.slug])),
        "offers": {
            "@type": "Offer",
            "url": absolute(reverse("product_detail", args=[product.slug])),
            "priceCurrency": "IRR",
            "price": str(product.final_price * 10),  # تومان → ریال برای schema
            "availability": "https://schema.org/" + ("InStock" if product.in_stock else "OutOfStock"),
            "itemCondition": "https://schema.org/NewCondition",
            "seller": {"@type": "Organization", "name": SiteSettings.load().shop_name},
        },
    }
    if product.brand:
        data["brand"] = {"@type": "Brand", "name": product.brand}
    if product.image:
        data["image"] = [absolute(product.image.url)]
    return _ld(data)


def store_json_ld(shop):
    data = {
        "@context": "https://schema.org",
        "@type": "Store",
        "name": shop.shop_name,
        "url": absolute("/"),
        "priceRange": "$$",
        "currenciesAccepted": "IRR",
        "paymentAccepted": "Credit Card, Debit Card",
    }
    if shop.phone:
        data["telephone"] = shop.phone
    if shop.address:
        data["address"] = {
            "@type": "PostalAddress",
            "addressCountry": "IR",
            "streetAddress": shop.address,
        }
    links = [u for u in (shop.instagram_url, shop.telegram_url, shop.eitaa_url, getattr(shop, "whatsapp_url", "")) if u]
    if links:
        data["sameAs"] = links
    return _ld(data)


def breadcrumb_json_ld(product):
    steps = [
        ("خانه", reverse("home")),
        (product.category.name, reverse("category", args=[product.category.slug])),
        (product.name, reverse("product_detail", args=[product.slug])),
    ]
    return _ld({
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i, "name": name, "item": absolute(path)}
            for i, (name, path) in enumerate(steps, 1)
        ],
    })


def sitemap(request):
    """نقشه سایت با lastmod تقریبی و اولویت منطقی."""
    entries = []

    def add(path, priority="0.5", changefreq="weekly", lastmod=None):
        loc = escape(absolute(path))
        row = f"<url><loc>{loc}</loc><changefreq>{changefreq}</changefreq><priority>{priority}</priority>"
        if lastmod:
            row += f"<lastmod>{lastmod.date().isoformat()}</lastmod>"
        row += "</url>"
        entries.append(row)

    add(reverse("home"), "1.0", "daily")
    for name in ("about", "rules", "contact"):
        add(reverse(name), "0.4", "monthly")

    for c in Category.objects.filter(products__is_active=True).distinct().only("slug"):
        add(reverse("category", args=[c.slug]), "0.7", "daily")

    for p in Product.objects.filter(is_active=True).only("slug", "created_at"):
        add(reverse("product_detail", args=[p.slug]), "0.8", "weekly", getattr(p, "created_at", None))

    if SiteSettings.load().show_bundles:
        bundles = Bundle.objects.filter(is_active=True, items__isnull=False).distinct().only("slug")
        if bundles:
            add(reverse("bundles"), "0.6", "weekly")
            for b in bundles:
                add(reverse("bundle", args=[b.slug]), "0.6", "weekly")

    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + "".join(entries)
        + "</urlset>"
    )
    return HttpResponse(xml, content_type="application/xml")


def robots(request):
    admin = settings.ADMIN_URL.lstrip("/")
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /cart/",
        "Disallow: /checkout/",
        "Disallow: /account/",
        "Disallow: /login/",
        "Disallow: /register/",
        "Disallow: /pay/",
        "Disallow: /invoice/",
        "Disallow: /search/",
        "Disallow: /staff/",
        f"Disallow: /{admin}",
        f"Sitemap: {absolute('/sitemap.xml')}",
        "",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain")

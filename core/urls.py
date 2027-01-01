"""مسیرهای بخش فروشگاه."""
from django.urls import path, register_converter

from . import seo, views
from .converters import UnicodeSlugConverter

register_converter(UnicodeSlugConverter, "uslug")

urlpatterns = [
    path("", views.home, name="home"),
    path("sitemap.xml", seo.sitemap, name="sitemap"),
    path("robots.txt", seo.robots, name="robots"),
    path("category/<uslug:slug>/", views.category_detail, name="category"),
    path("product/<uslug:slug>/", views.product_detail, name="product_detail"),
    path("product/<uslug:slug>/comment/", views.add_comment, name="add_comment"),
    path("bundles/", views.bundle_list, name="bundles"),
    path("bundle/<uslug:slug>/", views.bundle_detail, name="bundle"),
    path("bundle/<uslug:slug>/add/", views.bundle_add, name="bundle_add"),
    path("search/", views.search_view, name="search"),
    path("search/suggest/", views.search_suggest, name="search_suggest"),
    path("rules/", views.rules, name="rules"),
    path("about/", views.about, name="about"),
    path("contact/", views.contact, name="contact"),

    path("login/", views.login_request, name="login"),
    path("login/verify/", views.login_verify, name="login_verify"),
    path("register/", views.register, name="register"),
    path("logout/", views.logout_view, name="logout"),

    path("account/", views.account, name="account"),
    path("account/orders/<str:number>/", views.order_tracking, name="order_tracking"),
    path("account/profile/", views.complete_profile, name="complete_profile"),
    path("account/delete/", views.delete_account, name="delete_account"),
    path("account/admin/", views.admin_help, name="admin_help"),

    path("cart/", views.cart_view, name="cart"),
    path("cart/add/<int:product_id>/", views.cart_add, name="cart_add"),
    path("cart/update/<int:item_id>/", views.cart_update, name="cart_update"),
    path("cart/remove/<int:item_id>/", views.cart_remove, name="cart_remove"),

    path("checkout/", views.checkout, name="checkout"),
    path("pay/callback/", views.payment_callback, name="payment_callback"),
    path("pay/<str:number>/", views.payment_start, name="payment_start"),
    path("invoice/<str:number>/", views.invoice, name="invoice"),
    path("staff/invoice/<str:number>/", views.seller_invoice, name="seller_invoice"),
]

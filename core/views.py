"""ویوهای سایت: کالاها، سبد، ثبت سفارش، پرداخت، فاکتور، حساب کاربری و پشتیبانی."""
import time

from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db.models import F, Q
from django.core.paginator import Paginator
from django.http import Http404, JsonResponse
from django.utils.http import url_has_allowed_host_and_scheme
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from . import gateways, payments, seo, services
from . import search as searchlib
from .crypto import keyed_hash
from .forms import AddressForm, CheckoutContactForm, CommentForm, OTPForm, PhoneForm, RegisterForm, SupportForm
from .models import (
    OTP_TTL_SECONDS, Bundle, CartItem, Category, Invoice, Order, OrderStatusHistory,
    Payment, Product, ReturnRequest, SiteSettings, User,
)
from .services import OTPError


def _over_limit(key, limit, window_seconds):
    """شمارش ساده برای محدودیت نرخ. True یعنی بیش از حد است."""
    # اگر کلید تازه است، با add اتمیک‌تر مقداردهی اولیه می‌شود
    if cache.add(key, 1, window_seconds):
        return False
    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, window_seconds)
        return False
    return count > limit


def _safe_next(request, default):
    """آدرس بازگشت را فقط اگر داخل همین سایت باشد می‌پذیرد (جلوگیری از Open Redirect)."""
    target = request.POST.get("next") or request.GET.get("next") or ""
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return target
    return default


def client_ip(request):
    """
    پشت Nginx، آخرین مقدار X-Forwarded-For را Nginx اضافه کرده و قابل جعل نیست.
    ابتدای این هدر به دست کاربر است و نباید به‌عنوان IP واقعی استفاده شود.
    """
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.META.get("REMOTE_ADDR")


# ---------- صفحات عمومی و کالاها ----------


def _search_candidates(query, limit=400):
    """کاندیدهای جستجو را از دیتابیس محدود می‌کند تا همه کالاها در RAM لود نشوند."""
    tokens = searchlib.tokenize(query)
    qs = Product.objects.filter(is_active=True).select_related("category").only(
        "id", "name", "slug", "description", "hashtags", "brand", "price", "discount_percent", "category_id", "is_active",
    )
    if not tokens:
        return [], tokens
    # فیلتر تقریبی SQL برای محدود کردن مجموعه؛ رتبه‌بندی نهایی با موتور فارسی است
    broad = Q()
    for token in tokens:
        broad |= (
            Q(name__icontains=token)
            | Q(hashtags__icontains=token)
            | Q(description__icontains=token)
            | Q(brand__icontains=token)
        )
    candidates = list(qs.filter(broad)[:limit])
    if len(candidates) < 20 and len(tokens) > 1:
        # اگر تنگ شد، با OR ساده‌تر دوباره
        candidates = list(qs.filter(broad)[:limit])
    return candidates, tokens


def home(request):
    settings_obj = SiteSettings.load()
    context = {
        "categories": Category.objects.all(),
        "products": Product.objects.filter(is_active=True).select_related("category")[:12],
        "settings_obj": settings_obj,
        "store_ld": seo.store_json_ld(settings_obj),
    }
    return render(request, "core/home.html", context)


def category_detail(request, slug):
    category = get_object_or_404(Category, slug=slug)
    orders = {"new": "-created_at", "cheap": "price", "expensive": "-price"}
    sort = request.GET.get("sort")
    sort = sort if sort in orders else "new"
    # مرتب‌سازی قیمت بر اساس قیمت پس از تخفیف
    products = category.products.filter(is_active=True).annotate(
        paid=F("price") * (100 - F("discount_percent"))
    ).order_by(orders[sort].replace("price", "paid"), "-pk")
    brands = sorted(set(category.products.filter(is_active=True).exclude(brand="").values_list("brand", flat=True)))
    params = {}
    brand = request.GET.get("brand", "")
    if brand in brands:
        products = products.filter(brand=brand)
        params["brand"] = brand
    if request.GET.get("stock") == "1":
        products = products.filter(in_stock=True)
        params["stock"] = "1"
    for name, lookup in (("min", "paid__gte"), ("max", "paid__lte")):
        raw = request.GET.get(name, "").replace(",", "").replace("٬", "").strip()
        if raw.isdecimal() and len(raw) <= 10:  # ورودی نامعتبر نادیده گرفته می‌شود
            products = products.filter(**{lookup: int(raw) * 100})
            params[name] = int(raw)
    page = Paginator(products, 24).get_page(request.GET.get("page"))
    return render(request, "core/product_list.html", {
        "category": category, "products": page, "sort": sort, "brands": brands, "f": params,
        "filters": urlencode(params),
    })


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.select_related("category").prefetch_related("images"), slug=slug, is_active=True
    )
    comments = product.comments.filter(is_approved=True).select_related("user")
    return render(
        request,
        "core/product.html",
        {"product": product, "comments": comments, "comment_form": CommentForm(),
         "json_ld": seo.product_json_ld(product), "breadcrumb_ld": seo.breadcrumb_json_ld(product),
         "related": Product.objects.filter(category=product.category, is_active=True).exclude(pk=product.pk).select_related("category")[:4], "site_url": settings.SITE_URL.rstrip("/")},
    )


@login_required
@require_POST
def add_comment(request, slug):
    product = get_object_or_404(Product, slug=slug, is_active=True)
    if _over_limit(f"comment:{request.user.pk}", 5, 600):
        messages.error(request, "نظرات زیادی در مدت کوتاه ثبت شده است؛ چند دقیقه دیگر دوباره تلاش کنید.")
        return redirect("product_detail", slug=slug)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.product = product
        comment.user = request.user
        comment.save()  # نظر تا تأیید ادمین نمایش داده نمی‌شود
        messages.success(request, "نظر شما ثبت شد و پس از تأیید ادمین نمایش داده می‌شود.")
    else:
        messages.error(request, "نظر وارد شده معتبر نیست.")
    return redirect("product_detail", slug=slug)


def search_view(request):
    """صفحه جستجوی کالا: نام، هشتگ‌ها و توضیحات کالا را می‌گردد."""
    query = (request.GET.get("q") or "").strip()[:100]
    outcome = {"items": [], "approximate": False, "suggestion": ""}
    if query:
        products, _ = _search_candidates(query)
        if not products:
            products = list(Product.objects.filter(is_active=True).select_related("category").only("id","name","slug","description","hashtags","brand","price","discount_percent","category_id","is_active")[:300])
        outcome = searchlib.search(products, query)
    page = Paginator(outcome["items"], 24).get_page(request.GET.get("page"))
    return render(request, "core/search.html", {
        "query": query, "page": page, "total": len(outcome["items"]),
        "approximate": outcome["approximate"], "suggestion": outcome["suggestion"],
    })


def search_suggest(request):
    """پیشنهاد زنده کالا هنگام تایپ؛ فقط نام و آدرس کالا برمی‌گرداند."""
    query = (request.GET.get("q") or "").strip()[:100]
    if len(query) < 2 or _over_limit(f"suggest:{client_ip(request)}", 120, 60):
        return JsonResponse({"items": []})
    products, _ = _search_candidates(query, limit=150)
    found = searchlib.search(products, query)["items"][:6]
    return JsonResponse({"items": [
        {"name": p.name, "url": reverse("product_detail", args=[p.slug]), "price": p.final_price} for p in found
    ]})


def rules(request):
    return render(request, "core/rules.html", {"settings_obj": SiteSettings.load()})


def about(request):
    return render(request, "core/about.html", {"settings_obj": SiteSettings.load()})


def contact(request):
    if request.method == "POST":
        form = SupportForm(request.POST)
        key = f"contact:{client_ip(request)}"
        sent = cache.get(key, 0)
        if sent >= 5:
            messages.error(request, "تعداد پیام‌ها زیاد است. یک ساعت دیگر دوباره تلاش کنید.")
            return redirect("contact")
        if form.is_valid():
            cache.set(key, sent + 1, 3600)
            message = form.save(commit=False)
            if request.user.is_authenticated:
                message.user = request.user
            message.save()
            messages.success(request, "پیام شما ثبت شد؛ کارشناسان ما به‌زودی پاسخ می‌دهند.")
            return redirect("contact")
    else:
        initial = {}
        if request.user.is_authenticated:
            initial = {"name": request.user.full_name, "phone": request.user.phone}
        form = SupportForm(initial=initial)
    return render(request, "core/form.html", {"form": form, "title": "ارتباط با ما", "submit_label": "ارسال پیام"})


# ---------- ورود با پیامک ----------

def login_request(request):
    if request.method == "POST":
        form = PhoneForm(request.POST)
        if form.is_valid():
            phone = form.cleaned_data["phone"]
            try:
                services.issue_otp(phone, client_ip(request))
            except OTPError as exc:
                messages.error(request, str(exc))
            else:
                request.session["otp_sent_at"] = int(time.time())
                request.session["otp_phone"] = phone  # فقط شماره در نشست می‌ماند؛ کد هرگز ذخیره نمی‌شود
                request.session["otp_next"] = _safe_next(request, "")  # آدرس بازگشت، پس از ورود استفاده می‌شود
                return redirect("login_verify")
    else:
        form = PhoneForm()
    return render(request, "core/form.html", {"form": form, "title": "ورود / ثبت‌نام", "submit_label": "دریافت کد"})


def login_verify(request):
    phone = request.session.get("otp_phone")
    if not phone:
        return redirect("login")
    if request.method == "POST":
        if _over_limit(f"otp_try:{client_ip(request)}", 30, 600):
            messages.error(request, "تلاش‌های ناموفق زیاد است. چند دقیقه دیگر دوباره امتحان کنید.")
            return redirect("login")
        form = OTPForm(request.POST)
        if form.is_valid() and services.verify_otp(phone, form.cleaned_data["code"]):
            request.session.pop("otp_phone", None)
            user = User.objects.filter(phone_hash=keyed_hash(phone)).first()
            if user is None:
                user = User.objects.create_user_by_phone(phone)
                request.session["new_user_id"] = user.pk
                return redirect("register")
            if not user.is_active:
                messages.error(request, "این حساب غیرفعال است.")
                return redirect("login")
            if user.is_staff:
                # مدیران فقط با رمز و از پنل وارد می‌شوند؛ کد پیامکی به‌تنهایی دسترسی مدیریتی نمی‌دهد
                messages.info(request, "حساب مدیر فقط با رمز عبور و از پنل مدیریت وارد می‌شود.")
                return redirect("admin:login")
            if not user.first_name:
                # ثبت‌نام قبلی کامل نشده؛ کاربر باید نام خود را وارد کند
                request.session["new_user_id"] = user.pk
                return redirect("register")
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            return redirect(request.session.pop("otp_next", "") or "account")
        messages.error(request, "کد نامعتبر یا منقضی شده است.")
    else:
        form = OTPForm()
    remaining = max(0, request.session.get("otp_sent_at", 0) + OTP_TTL_SECONDS - int(time.time()))
    return render(request, "core/login_verify.html", {"form": form, "phone": phone, "remaining": remaining})


def register(request):
    """ثبت‌نام کاربر جدید: نام و نام خانوادگی؛ تکمیل پروفایل (آدرس) بعداً انجام می‌شود."""
    user_id = request.session.get("new_user_id")
    if not user_id:
        return redirect("login")
    user = get_object_or_404(User, pk=user_id, is_active=True, is_staff=False)
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user.first_name = form.cleaned_data["first_name"]
            user.last_name = form.cleaned_data["last_name"]
            user.save(update_fields=["first_name", "last_name"])
            request.session.pop("new_user_id", None)
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            messages.success(request, "ثبت‌نام انجام شد. برای ثبت سفارش، آدرس خود را تکمیل کنید.")
            return redirect("account")
    else:
        form = RegisterForm()
    return render(request, "core/form.html", {"form": form, "title": "ثبت‌نام", "submit_label": "ثبت‌نام"})


@require_POST
def logout_view(request):
    logout(request)
    return redirect("home")


# ---------- حساب کاربری و تکمیل پروفایل ----------

@login_required
def account(request):
    cart_items, cart_subtotal, _ = services.cart_totals(services.cart_for(request.user))
    return render(request, "core/account.html", {
        "support_messages": request.user.support_messages.all(),
        "cart_items": cart_items,
        "cart_subtotal": cart_subtotal,
        "addresses": request.user.addresses.all(),
        "orders": request.user.orders.select_related("invoice"),
    })


@login_required
def complete_profile(request):
    if request.method == "POST":
        form = AddressForm(request.POST)
        if form.is_valid():
            address = form.save(commit=False)
            address.user = request.user
            address.save()
            messages.success(request, "آدرس ذخیره شد. پروفایل شما تکمیل شد.")
            return redirect("account")
    else:
        form = AddressForm()
    return render(request, "core/form.html", {"form": form, "title": "تکمیل پروفایل و افزودن آدرس", "submit_label": "ذخیره آدرس"})


@login_required
@require_POST
def delete_account(request):
    """حذف حساب کاربری: اطلاعات شخصی پاک و سفارش‌ها و فاکتورها حفظ می‌شوند."""
    user = request.user
    logout(request)
    user.soft_delete()
    messages.success(request, "حساب شما حذف شد.")
    return redirect("home")


# ---------- سبد خرید ----------

@login_required
def cart_view(request):
    cart = services.cart_for(request.user)
    items, subtotal, shipping = services.cart_totals(cart)
    set_off, set_names = services.bundle_discount(items)
    return render(request, "core/cart.html", {"set_off": set_off, "set_names": set_names, "payable": subtotal + shipping - set_off, "items": items, "subtotal": subtotal, "shipping": shipping})


@login_required
@require_POST
def cart_add(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    if not product.in_stock:
        messages.error(request, "این کالا در حال حاضر ناموجود است.")
        return redirect("product_detail", slug=product.slug)
    cart = services.cart_for(request.user)
    item, created = CartItem.objects.get_or_create(cart=cart, product=product, defaults={"quantity": 1})
    if not created:
        item.quantity = min(item.quantity + 1, 20)
        item.save(update_fields=["quantity"])
    messages.success(request, f"«{product.name}» به سبد خرید اضافه شد.")
    return redirect(_safe_next(request, "cart"))


@login_required
@require_POST
def cart_update(request, item_id):
    item = get_object_or_404(CartItem, pk=item_id, cart__user=request.user)
    try:
        quantity = int(request.POST.get("quantity", 1))
    except ValueError:
        quantity = 1
    if quantity <= 0:
        item.delete()
    else:
        item.quantity = min(quantity, 20)
        item.save(update_fields=["quantity"])
    return redirect("cart")


@login_required
@require_POST
def cart_remove(request, item_id):
    get_object_or_404(CartItem, pk=item_id, cart__user=request.user).delete()
    return redirect("cart")


# ---------- ثبت سفارش و پرداخت ----------

@login_required
def checkout(request):
    cart = services.cart_for(request.user)
    items, subtotal, shipping = services.cart_totals(cart)
    addresses = request.user.addresses.all()
    if not items:
        messages.info(request, "سبد خرید شما خالی است.")
        return redirect("cart")
    if not addresses.exists():
        messages.info(request, "برای ثبت سفارش، ابتدا آدرس خود را ثبت کنید.")
        return redirect("complete_profile")

    email_form = CheckoutContactForm(initial={"email": request.user.email})
    code_text = request.session.get("code", "")
    if request.method == "POST":
        code_text = request.POST.get("code", "").strip()[:30]
        request.session["code"] = code_text
    code = None
    if code_text:
        try:
            code = services.find_code(code_text, items)
        except ValueError as exc:
            messages.error(request, str(exc))
            request.session.pop("code", None)
    off = code.amount_for(items) if code else 0
    set_off, set_names = services.bundle_discount(items)
    if set_off > off:
        off = set_off
        code_wins = False
    else:
        code_wins, set_names = bool(code), ""

    if request.method == "POST" and "apply_code" in request.POST:
        email_form = CheckoutContactForm(initial={"email": request.POST.get("email", "")})
    elif request.method == "POST" and not (code_text and not code):  # کد نامعتبر: بدون تأیید مشتری پرداخت نشود
        email_form = CheckoutContactForm(request.POST)
        address = services.user_address_for_order(request.user, request.POST.get("address"))
        if not request.POST.get("accept_rules"):
            messages.error(request, "برای خرید باید قوانین و مقررات را بپذیرید.")
        elif address is None:
            messages.error(request, "آدرس انتخابی معتبر نیست.")
        elif not email_form.is_valid():
            messages.error(request, "لطفاً یک ایمیل معتبر وارد کنید.")
        else:
            try:
                order = services.create_order(request.user, cart, address, email_form.cleaned_data["email"], code_text)
            except ValueError as exc:
                messages.error(request, str(exc))
            else:
                return redirect("payment_start", number=order.number)

    return render(request, "core/checkout.html", {
        "items": items, "subtotal": subtotal, "shipping": shipping,
        "addresses": addresses, "total": subtotal + shipping - off, "code": code, "off": off, "code_wins": code_wins, "set_names": set_names,
        "selected": request.POST.get("address", ""), "email_form": email_form, "gateways": gateways.available(),
    })


@login_required
def payment_start(request, number):
    order = get_object_or_404(Order, number=number, user=request.user, status=Order.Status.PENDING)
    if not services.order_still_payable(order):
        messages.error(request, "مهلت یا شرایط این سفارش تغییر کرده است؛ لطفاً دوباره ثبت سفارش کنید.")
        return redirect("cart")
    callback = settings.SITE_URL.rstrip("/") + reverse("payment_callback")
    track_id, pay_url = payments.request_payment(
        amount=order.total,
        description=f"سفارش {order.number}",
        callback_url=callback,
        phone=request.user.phone,
        order_id=order.number,
    )
    if not track_id:
        messages.error(request, "اتصال به درگاه پرداخت برقرار نشد؛ لطفاً دوباره تلاش کنید.")
        return redirect("account")
    # درخواست‌های قبلی باز را ببند تا چند trackId برای یک سفارش نماند
    Payment.objects.filter(order=order, status=Payment.Status.PENDING).exclude(
        authority=track_id
    ).update(status=Payment.Status.FAILED)
    Payment.objects.update_or_create(
        authority=track_id,
        defaults={"order": order, "amount": order.total, "status": Payment.Status.PENDING},
    )
    return redirect(pay_url)


@login_required
def payment_callback(request):
    # زیبال: success=1|0 ، trackId ، status ، orderId
    track_id = request.GET.get("trackId") or request.GET.get("Authority") or ""
    payment = Payment.objects.select_related("order").filter(
        authority=track_id, order__user=request.user
    ).first()
    if payment is None:
        raise Http404
    order = payment.order
    if payment.status == Payment.Status.SUCCESS:  # بازدید دوباره از آدرس بازگشت
        return redirect("invoice", number=order.number)

    # success=1 یعنی کاربر پرداخت را تکمیل کرده؛ در غیر این صورت لغو/ناموفق
    success_flag = request.GET.get("success")
    status_ok = request.GET.get("Status") == "OK"  # سازگاری با زرین‌پال قدیمی
    if success_flag is not None:
        paid_ok = success_flag == "1"
    else:
        paid_ok = status_ok

    if not paid_ok:
        payment.status = Payment.Status.FAILED
        payment.save(update_fields=["status"])
        messages.error(request, "پرداخت لغو شد.")
        return redirect("account")

    success, ref_id = payments.verify_payment(track_id, payment.amount)
    if success is None:  # وضعیت نامشخص است؛ پرداخت نباید ناموفق ثبت شود
        messages.error(request, "ارتباط با درگاه برقرار نشد. همین صفحه را چند دقیقه دیگر دوباره باز کنید.")
        return redirect("account")
    if not success:
        payment.status = Payment.Status.FAILED
        payment.save(update_fields=["status"])
        messages.error(request, "تأیید پرداخت ناموفق بود.")
        return redirect("account")
    if services.mark_order_paid(order, track_id, ref_id):
        messages.success(request, "پرداخت با موفقیت انجام شد.")
        return redirect("invoice", number=order.number)
    if Invoice.objects.filter(order=order).exists():
        messages.warning(request, f"این سفارش قبلاً پرداخت شده بود. برای پیگیری کد {ref_id} را به پشتیبانی بدهید.")
        return redirect("invoice", number=order.number)
    messages.error(request, f"پرداخت دریافت شد اما سفارش لغو شده است. با کد پیگیری {ref_id} به پشتیبانی پیام دهید.")
    return redirect("contact")


@login_required
def admin_help(request):
    """فقط مدیران به پنل مدیریت هدایت می‌شوند؛ بقیه به خانه برمی‌گردند."""
    if not request.user.is_staff:
        return redirect("home")
    return redirect("admin:index")


@login_required
def invoice(request, number):
    order = get_object_or_404(Order.objects.select_related("invoice"), number=number, user=request.user)
    invoice_obj = get_object_or_404(Invoice, order=order)
    return render(request, "core/invoice.html", {
        "order": order, "invoice": invoice_obj, "snapshot": invoice_obj.snapshot,
        "items": invoice_obj.snapshot.get("items", []),
        "shop": SiteSettings.load(), "seller_view": False,
    })


@login_required
def seller_invoice(request, number):
    """نسخه فروشنده فقط برای کارکنان مجاز فروشگاه."""
    if not request.user.is_staff:
        raise Http404
    order = get_object_or_404(Order.objects.select_related("invoice"), number=number)
    invoice_obj = get_object_or_404(Invoice, order=order)
    return render(request, "core/invoice.html", {
        "order": order, "invoice": invoice_obj, "snapshot": invoice_obj.snapshot,
        "items": invoice_obj.snapshot.get("items", []),
        "shop": SiteSettings.load(), "seller_view": True,
    })


def bundle_list(request):
    bundles = Bundle.objects.filter(is_active=True, items__isnull=False).distinct().prefetch_related("items__product")
    return render(request, "core/bundle_list.html", {"bundles": bundles})


def bundle_detail(request, slug):
    bundle = get_object_or_404(Bundle.objects.prefetch_related("items__product"), slug=slug, is_active=True)
    return render(request, "core/bundle.html", {"bundle": bundle})


@login_required
@require_POST
def bundle_add(request, slug):
    bundle = get_object_or_404(Bundle, slug=slug, is_active=True)
    if not bundle.available:
        messages.error(request, "بعضی کالاهای این پکیج فعلاً موجود نیست.")
        return redirect("bundle", slug=slug)
    cart = services.cart_for(request.user)
    for row in bundle.items.all():
        item, created = CartItem.objects.get_or_create(cart=cart, product=row.product, defaults={"quantity": row.quantity})
        if not created:
            item.quantity = min(item.quantity + row.quantity, 20)
            item.save(update_fields=["quantity"])
    messages.success(request, f"پکیج «{bundle.name}» به سبد خرید اضافه شد.")
    return redirect("cart")


@login_required
def order_tracking(request, number):
    # A customer can only view and submit requests for their own order.
    order = get_object_or_404(
        Order.objects.prefetch_related("status_history", "requests"),
        number=number,
        user=request.user,
    )
    form_values = {"kind": "complaint", "subject": "", "description": ""}
    form_error = ""

    if request.method == "POST":
        kind = (request.POST.get("kind") or "complaint").strip()
        subject = (request.POST.get("subject") or "").strip()
        description = (request.POST.get("description") or "").strip()
        form_values = {"kind": kind, "subject": subject, "description": description}

        if kind not in ReturnRequest.Kind.values:
            form_error = "نوع درخواست انتخاب‌شده معتبر نیست."
        elif not (2 <= len(subject) <= 160):
            form_error = "موضوع باید بین ۲ تا ۱۶۰ نویسه باشد."
        elif not (5 <= len(description) <= 3000):
            form_error = "توضیحات باید بین ۵ تا ۳۰۰۰ نویسه باشد."
        elif order.status == Order.Status.CANCELLED:
            form_error = "برای سفارش لغوشده امکان ثبت درخواست جدید وجود ندارد."
        elif kind == ReturnRequest.Kind.RETURN and order.status not in (Order.Status.PAID, Order.Status.PREPARING, Order.Status.SHIPPED):
            form_error = "درخواست مرجوعی فقط برای سفارش پرداخت‌شده، در حال آماده‌سازی یا ارسال‌شده قابل ثبت است؛ برای مشکل پرداخت، شکایت ثبت کنید."
        elif order.requests.filter(
            kind=kind,
            status__in=[ReturnRequest.Status.NEW, ReturnRequest.Status.REVIEW],
        ).exists():
            form_error = "یک درخواست از همین نوع برای این سفارش در حال پیگیری است. ابتدا نتیجه آن را بررسی کنید."
        else:
            from django.db import IntegrityError, transaction
            try:
                with transaction.atomic():
                    support_request = ReturnRequest(
                        order=order,
                        user=request.user,
                        kind=kind,
                        subject=subject,
                        description=description,
                    )
                    support_request.full_clean()
                    support_request.save()
            except (ValidationError, IntegrityError):
                form_error = "ثبت درخواست انجام نشد. اطلاعات را بررسی کنید و دوباره تلاش کنید."
            else:
                messages.success(request, "درخواست شما با موفقیت ثبت شد. کد پیگیری: #" + str(support_request.pk))
                return redirect("order_tracking", number=number)

        messages.error(request, form_error)

    progression = [Order.Status.PENDING, Order.Status.PAID, Order.Status.PREPARING, Order.Status.SHIPPED]
    current_index = progression.index(order.status) if order.status in progression else -1
    tracking_steps = [
        {
            "number": index + 1,
            "status": status,
            "label": status.label,
            "done": current_index >= index,
            "current": current_index == index,
        }
        for index, status in enumerate(progression)
    ]
    return render(request, "core/order_tracking.html", {
        "order": order,
        "tracking_steps": tracking_steps,
        "history": order.status_history.all(),
        "requests": order.requests.all(),
        "form_values": form_values,
        "form_error": form_error,
        "can_complain": order.status != Order.Status.CANCELLED,
        "can_return": order.status in (Order.Status.PAID, Order.Status.PREPARING, Order.Status.SHIPPED),
    })


"""منطق کسب‌وکار: کد ورود، سبد خرید و ثبت سفارش. ویوها فقط این توابع را صدا می‌زنند."""
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .crypto import keyed_hash
from .models import AdminAuditLog, Bundle, DiscountCode, Product, Address, Cart, CartItem, Invoice, Order, OrderItem, OrderStatusHistory, OTPCode, Payment, SiteSettings
from .sms import SMSError, send_otp, send_order_update


class OTPError(Exception):
    pass


def issue_otp(phone, ip):
    """ساخت و ارسال کد ورود، با محدودیت تعداد درخواست."""
    phone_hash = keyed_hash(phone)
    ten_minutes_ago = timezone.now() - timedelta(minutes=10)
    hour_ago = timezone.now() - timedelta(hours=1)
    day_ago = timezone.now() - timedelta(days=1)
    code = f"{secrets.randbelow(10**6):06d}"
    # اول ثبت و بعد شمارش؛ تا درخواست‌های هم‌زمان نتوانند از سقف‌ها رد شوند
    otp = OTPCode.objects.create(phone_hash=phone_hash, ip=ip, code_hash=keyed_hash(f"{phone_hash}:{code}"))
    mine = OTPCode.objects.filter(phone_hash=phone_hash)
    error = None
    here = mine.filter(ip=ip)
    if here.filter(created_at__gte=ten_minutes_ago).count() > 3:
        error = "تعداد درخواست کد زیاد است؛ ۱۰ دقیقه دیگر تلاش کنید."
    elif here.filter(created_at__gte=day_ago).count() > 10 or mine.filter(created_at__gte=day_ago).count() > 30:
        error = "سقف درخواست کد امروز پر شده است؛ فردا دوباره تلاش کنید."
    elif ip and OTPCode.objects.filter(ip=ip, created_at__gte=hour_ago).count() > 10:
        error = "از این دستگاه درخواست زیاد ارسال شده است؛ بعداً تلاش کنید."
    if not error and OTPCode.objects.filter(created_at__gte=day_ago).count() > settings.SMS_DAILY_LIMIT:
        error = "ارسال پیامک موقتاً ممکن نیست؛ بعداً تلاش کنید."
    if error:
        otp.delete()
        raise OTPError(error)
    try:
        send_otp(phone, code)
    except SMSError as exc:
        raise OTPError(str(exc))


@transaction.atomic
def verify_otp(phone, code):
    """کد را بررسی می‌کند. در صورت موفقیت True و در غیر این صورت False برمی‌گرداند."""
    phone_hash = keyed_hash(phone)
    otp = OTPCode.objects.select_for_update().filter(phone_hash=phone_hash, used=False).order_by("-created_at").first()
    if otp is None or not otp.is_valid():
        return False
    expected = keyed_hash(f"{phone_hash}:{code}")
    if not secrets.compare_digest(expected, otp.code_hash):
        otp.attempts += 1
        otp.save(update_fields=["attempts"])
        return False
    # پس از ورود موفق، هیچ کد قبلی این شماره قابل استفاده نیست
    OTPCode.objects.filter(phone_hash=phone_hash, used=False).update(used=True)
    return True


def cart_for(user):
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


def cart_totals(cart):
    """جمع کالاها و هزینه ارسال را بر اساس تنظیمات سایت حساب می‌کند."""
    items = list(cart.items.select_related("product"))
    subtotal = sum(item.product.final_price * item.quantity for item in items)
    settings_obj = SiteSettings.load()
    shipping = settings_obj.shipping_cost
    if settings_obj.free_shipping_from and subtotal >= settings_obj.free_shipping_from:
        shipping = 0
    return items, subtotal, shipping


def find_code(text, items):
    """کد معتبر برای این سبد، یا ValueError با پیام مناسب مشتری."""
    code = DiscountCode.objects.filter(code=text.strip().upper()).first()
    if code is None or not code.usable:
        raise ValueError("کد تخفیف معتبر نیست یا مهلت آن تمام شده است.")
    if not code.amount_for(items):
        raise ValueError("این کد برای کالاهای سبد شما نیست.")
    return code


@transaction.atomic
def create_order(user, cart, address, email="", code_text=""):
    """
    سفارش را از روی سبد و آدرس انتخابی می‌سازد.
    قبل از ساخت سفارش، موجود بودن کالاها بررسی می‌شود و آدرس روی سفارش کپی می‌شود.
    """
    items, subtotal, shipping = cart_totals(cart)
    if not items:
        raise ValueError("سبد خرید خالی است")
    for item in items:
        if not item.product.is_active or not item.product.in_stock:
            raise ValueError(f"«{item.product.name}» در حال حاضر موجود نیست")
        if item.product.stock is not None and item.quantity > item.product.stock:
            raise ValueError(f"از «{item.product.name}» فقط {item.product.stock} عدد موجود است")

    if subtotal + shipping > 2_147_483_647:
        raise ValueError("مبلغ سفارش بیش از حد مجاز است؛ لطفاً آن را در چند سفارش ثبت کنید.")

    code, off = None, 0
    if code_text:
        DiscountCode.objects.select_for_update().filter(code=code_text.strip().upper()).first()  # قفل برای سقف استفاده
        code = find_code(code_text, items)
        held = Order.objects.filter(discount_code=code.code, status=Order.Status.PENDING,
                                    created_at__gte=timezone.now() - ORDER_PAY_WINDOW).exclude(user=user).count()
        if code.max_uses is not None and code.used_count + held >= code.max_uses:
            raise ValueError("ظرفیت این کد تخفیف پر شده است.")
        off = code.amount_for(items)

    # کد و تخفیف پکیج جمع نمی‌شوند؛ هر کدام بیشتر باشد
    set_off, set_names = bundle_discount(items)
    reason = code.reason if code else ""
    if set_off > off:
        code, off, reason = None, set_off, f"پکیج {set_names}"[:120]

    order = Order.objects.create(
        discount_code=code.code if code else "",
        discount_amount=off,
        discount_reason=reason,
        user=user,
        recipient_name=user.full_name,
        phone=user.phone,
        email=email,
        province=address.province,
        city=address.city,
        street=address.street,
        plate=address.plate,
        postal_code=address.postal_code,
        items_total=subtotal,
        shipping_cost=shipping,
        total=subtotal + shipping - off,
    )
    if email and user.email != email:
        user.email = email  # ایمیل برای سفارش‌های بعدی هم پیش‌فرض می‌شود
        user.save(update_fields=["email"])
    OrderItem.objects.bulk_create(
        [
            OrderItem(
                order=order,
                product=item.product,
                product_name=item.product.name,
                unit_price=item.product.final_price,
                quantity=item.quantity,
            )
            for item in items
        ]
    )
    return order


@transaction.atomic
def mark_order_paid(order, authority, ref_id):
    """پرداخت موفق را ثبت می‌کند، فاکتور می‌سازد و سبد خرید را خالی می‌کند."""
    # قفل ردیف سفارش: اگر دو callback همزمان برسند، فقط یکی پرداخت را ثبت می‌کند
    locked = Order.objects.select_for_update().get(pk=order.pk)
    if locked.status != Order.Status.PENDING:
        return False
    Payment.objects.filter(authority=authority).update(
        status=Payment.Status.SUCCESS, ref_id=ref_id, paid_at=timezone.now()
    )
    locked.status = Order.Status.PAID
    locked.needs_review = not order_items_unchanged(locked)
    # کم کردن موجودی؛ قفل ردیف‌ها مانع فروش هم‌زمان آخرین عدد می‌شود
    for item in locked.items.order_by("product_id"):
        product = Product.objects.select_for_update().filter(pk=item.product_id).first()
        if product is None or product.stock is None:
            continue
        if item.quantity > product.stock:
            locked.needs_review = True
        product.stock = max(product.stock - item.quantity, 0)
        product.save(update_fields=["stock", "in_stock"])
    locked.stock_taken = True
    if locked.discount_code:
        DiscountCode.objects.filter(code=locked.discount_code).update(used_count=F("used_count") + 1)
    locked.save(update_fields=["status", "needs_review", "stock_taken"])
    history = OrderStatusHistory.objects.create(order=locked, old_status=Order.Status.PENDING,
                                                new_status=Order.Status.PAID, note="تأیید پرداخت درگاه")
    transaction.on_commit(lambda: _send_status_sms(history.pk, locked.number, str(locked.phone), locked.get_status_display()))
    order.status = locked.status
    Invoice.objects.get_or_create(order=order)
    CartItem.objects.filter(cart__user=order.user, product__in=order.items.values("product")).delete()
    return True


ORDER_PAY_WINDOW = timedelta(minutes=30)


def order_still_payable(order):
    """سفارش قدیمی یا سفارشی که قیمت یا موجودی کالایش عوض شده، قابل پرداخت نیست."""
    if timezone.now() - order.created_at > ORDER_PAY_WINDOW:
        return False
    if order.discount_code:
        code = DiscountCode.objects.filter(code=order.discount_code).first()
        if code is None or not code.usable:
            return False
    if not order.discount_code and order.discount_amount:
        if bundle_discount(list(order.items.all()))[0] != order.discount_amount:
            return False
    if any(i.product and i.product.stock is not None and i.quantity > i.product.stock
           for i in order.items.select_related("product")):
        return False
    return order_items_unchanged(order)


def order_items_unchanged(order):
    items = list(order.items.select_related("product"))
    return bool(items) and all(
        item.product and item.product.is_active and item.product.in_stock
        and item.product.final_price == item.unit_price
        for item in items
    )


@transaction.atomic
def restore_stock(order):
    """با لغو سفارش، موجودی فقط یک بار برمی‌گردد."""
    if not Order.objects.filter(pk=order.pk, stock_taken=True).update(stock_taken=False):
        return
    for item in order.items.all():
        product = Product.objects.select_for_update().filter(pk=item.product_id).first()
        if product and product.stock is not None:
            product.stock += item.quantity
            product.save(update_fields=["stock", "in_stock"])


def user_address_for_order(user, address_id):
    address_id = str(address_id or "")
    if not address_id.isdecimal() or len(address_id) > 18:  # ورودی دستکاری‌شده نباید خطای سرور بدهد
        return None
    return Address.objects.filter(user=user, pk=address_id).first()


@transaction.atomic
def save_products(items, update_prices=False):
    """
    کالاهای اعتبارسنجی‌شده را ذخیره می‌کند؛ همه یا هیچ.
    اگر کالایی از قبل در همان دسته باشد، خطا می‌دهد و چیزی ذخیره نمی‌شود.
    """
    from .models import Category, Product

    for item in items:
        data = dict(item)
        given = data.pop("_given", [])
        category, _ = Category.objects.get_or_create(name=data.pop("category"))
        existing = Product.objects.filter(category=category, name=data["name"])
        if existing.exists():
            if update_prices:
                # فقط ستون‌هایی که در فایل مقدار دارند تغییر می‌کنند
                existing.update(price=data["price"], **{key: data[key] for key in given})
                continue
            raise ValueError(f"«{data['name']}» از قبل در دسته «{category.name}» وجود دارد؛ چیزی ذخیره نشد.")
        Product.objects.create(category=category, **data)
    return len(items)


def bundle_discount(items):
    """تخفیف پکیج‌هایی که همه کالاهایشان در سبد (یا سفارش) هست. هر عدد کالا فقط یک بار حساب می‌شود."""
    left = {i.product_id: i.quantity for i in items}
    total, names = 0, []
    for bundle in Bundle.objects.filter(is_active=True).order_by("-percent", "pk").prefetch_related("items__product"):
        rows = bundle.items.all()
        sets = min((left.get(r.product_id, 0) // r.quantity for r in rows), default=0)
        if not sets or not bundle.percent:
            continue
        total += bundle.full_price * sets * bundle.percent // 100
        names.append(bundle.name)
        for r in rows:
            left[r.product_id] -= r.quantity * sets
    return total, "، ".join(names)[:120]


def _send_status_sms(history_id, order_number, phone, status_label):
    try:
        if phone:
            send_order_update(phone, order_number, status_label)
            OrderStatusHistory.objects.filter(pk=history_id).update(sms_sent=True)
    except SMSError:
        # خطای پیامک در تاریخچه با sms_sent=False قابل مشاهده می‌ماند.
        return


def update_order_status(order, new_status, actor=None, note="", request=None):
    """تغییر وضعیت همراه با تاریخچه، ثبت مدیر و تلاش برای پیامک مشتری."""
    from django.db import transaction
    from .models import User
    if new_status not in Order.Status.values:
        raise ValueError("وضعیت سفارش نامعتبر است")
    with transaction.atomic():
        locked = Order.objects.select_for_update().get(pk=order.pk)
        old_status = locked.status
        if old_status == new_status:
            return None
        # مدیر می‌تواند وضعیت اشتباه را اصلاح کند؛ هر تغییر در تاریخچه ثبت می‌شود.
        # هنگام لغو، موجودی آزاد می‌شود. هنگام بازگرداندن سفارش لغوشده،
        # موجودی دوباره کنترل و رزرو می‌شود تا فروش بیش از موجودی رخ ندهد.
        if new_status == Order.Status.CANCELLED and locked.stock_taken:
            restore_stock(locked)
        elif old_status == Order.Status.CANCELLED and new_status != Order.Status.CANCELLED and not locked.stock_taken:
            items = list(locked.items.select_related("product"))
            for item in items:
                product = Product.objects.select_for_update().filter(pk=item.product_id).first()
                if product and product.stock is not None and product.stock < item.quantity:
                    raise ValueError(f"موجودی «{product.name}» برای فعال‌سازی دوباره سفارش کافی نیست.")
            for item in items:
                product = Product.objects.select_for_update().filter(pk=item.product_id).first()
                if product and product.stock is not None:
                    product.stock -= item.quantity
                    product.in_stock = product.stock > 0
                    product.save(update_fields=["stock", "in_stock"])
            locked.stock_taken = True
        locked.status = new_status
        locked.save(update_fields=["status"])
        history = OrderStatusHistory.objects.create(
            order=locked, old_status=old_status, new_status=new_status, actor=actor, note=note[:300]
        )
        if actor:
            AdminAuditLog.objects.create(
                actor=actor, action="order.status_changed", object_type="Order", object_id=str(locked.pk),
                details={"from": old_status, "to": new_status, "note": note[:300]},
                ip_address=(request.META.get("REMOTE_ADDR") if request else None),
            )
    _send_status_sms(history.pk, locked.number, str(locked.phone), locked.get_status_display())
    return history

from django.core.exceptions import ValidationError
from django.conf import settings
from .seals import parse_seal
"""مدل‌های فروشگاه: کاربر، آدرس، کالا، سفارش، پرداخت، فاکتور، نظرات و پشتیبانی."""
import secrets
import hashlib
import hmac
import json
from datetime import timedelta

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone
from django.utils.text import slugify

from .crypto import decrypt_text, encrypt_text, keyed_hash


def unique_slug(instance, prefix):
    """اسلاگ یکتا و حداکثر ۵۰ نویسه؛ نام تکراری یا بلند نباید باعث خطای سرور شود."""
    base = slugify(instance.name, allow_unicode=True)[:43].strip("-") or f"{prefix}-{secrets.token_hex(4)}"
    slug = base
    others = type(instance).objects.exclude(pk=instance.pk)
    while others.filter(slug=slug).exists():
        slug = f"{base}-{secrets.token_hex(3)}"
    return slug


class EncryptedTextField(models.TextField):
    """فیلد متنی که در دیتابیس رمزنگاری‌شده ذخیره می‌شود و هنگام خواندن رمزگشایی می‌شود."""

    def get_prep_value(self, value):
        return encrypt_text(super().get_prep_value(value) or "")

    def from_db_value(self, value, expression, connection):
        return decrypt_text(value) if value is not None else value


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _phone_values(self, phone):
        # Accept Persian/Arabic digits and common international Iranian formats.
        from .utils import normalize_phone
        normalized = normalize_phone(phone)
        if not normalized:
            raise ValidationError("شماره موبایل معتبر نیست؛ نمونه: 09120000000")
        return normalized, keyed_hash(normalized)

    def create_user_by_phone(self, phone, first_name="", last_name=""):
        """کاربر عادی را با شماره معتبر می‌سازد؛ ورود او با پیامک است."""
        phone, phone_hash = self._phone_values(phone)
        user = self.model(phone_hash=phone_hash, phone=phone,
                          first_name=first_name, last_name=last_name)
        user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_user(self, phone=None, password=None, **extra_fields):
        """سازگاری با ابزارهای استاندارد Django و ساخت کاربر با شماره موبایل."""
        supplied_hash = extra_fields.pop("phone_hash", None)
        if phone is None and supplied_hash:
            # createsuperuser مقدار USERNAME_FIELD یعنی phone_hash را می‌فرستد.
            if len(supplied_hash) == 64 and all(c in "0123456789abcdef" for c in supplied_hash.lower()):
                phone, phone_hash = "", supplied_hash.lower()
            else:
                phone, phone_hash = self._phone_values(supplied_hash)
        else:
            phone, phone_hash = self._phone_values(phone)
        user = self.model(phone_hash=phone_hash, phone=phone, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, phone=None, password=None, **extra_fields):
        """ساخت مدیر کل از طریق createsuperuser؛ هیچ رمز خامی در دیتابیس ذخیره نمی‌شود."""
        if not password:
            raise ValueError("برای مدیر باید رمز عبور تعیین شود")
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("مدیر کل باید is_staff=True داشته باشد")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("مدیر کل باید is_superuser=True داشته باشد")
        return self.create_user(phone=phone, password=password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    # شماره به‌صورت هش برای جستجو و رمزنگاری‌شده برای نمایش نگه‌داری می‌شود
    phone_hash = models.CharField(max_length=64, unique=True)
    phone = EncryptedTextField(blank=True)  # برگشت‌پذیر است تا فروشنده بتواند تماس بگیرد
    email = EncryptedTextField(blank=True, default="")
    first_name = EncryptedTextField(blank=True)
    last_name = EncryptedTextField(blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)
    deleted_at = models.DateTimeField(null=True, blank=True)
    totp_secret = EncryptedTextField(blank=True, default="")  # ورود دومرحله‌ای مدیر
    totp_last_step = models.PositiveBigIntegerField(default=0)  # هر کد فقط یک بار

    USERNAME_FIELD = "phone_hash"
    REQUIRED_FIELDS = []
    objects = UserManager()

    class Meta:
        verbose_name = "کاربر"
        verbose_name_plural = "کاربران"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def profile_complete(self):
        return self.addresses.exists()

    def soft_delete(self):
        """
        حذف حساب: اطلاعات شخصی پاک می‌شود اما سطر کاربر و سفارش‌ها و فاکتورها می‌مانند.
        هش شماره با مقدار تصادفی جایگزین می‌شود تا همان شماره بتواند دوباره ثبت‌نام کند.
        """
        self.is_active = False
        self.deleted_at = timezone.now()
        self.phone = ""
        self.email = ""
        self.first_name = ""
        self.last_name = ""
        self.phone_hash = f"deleted-{secrets.token_hex(16)}"
        self.set_unusable_password()
        self.save()
        self.addresses.all().delete()
        Cart.objects.filter(user=self).delete()

    def __str__(self):
        return self.full_name or "کاربر بی‌نام"


class Address(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="addresses")
    province = EncryptedTextField()
    city = EncryptedTextField()
    street = EncryptedTextField()
    plate = EncryptedTextField()
    postal_code = EncryptedTextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "آدرس"
        verbose_name_plural = "آدرس‌ها"

    def __str__(self):
        return f"{self.province}، {self.city}، {self.street} پلاک {self.plate}"


OTP_TTL_SECONDS = 120


class OTPCode(models.Model):
    """کد ورود یک‌بارمصرف. فقط هش کد ذخیره می‌شود، نه خود کد."""

    phone_hash = models.CharField(max_length=64, db_index=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    code_hash = models.CharField(max_length=64)
    attempts = models.PositiveSmallIntegerField(default=0)
    used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "کد ورود"
        verbose_name_plural = "کدهای ورود"
        indexes = [
            models.Index(fields=["phone_hash", "-created_at"], name="otp_phone_created"),
            models.Index(fields=["ip", "-created_at"], name="otp_ip_created"),
            models.Index(fields=["created_at"], name="otp_created"),
        ]

    def is_valid(self):
        return (
            not self.used
            and self.attempts < 5
            and timezone.now() - self.created_at < timedelta(seconds=OTP_TTL_SECONDS)
        )


class Category(models.Model):
    name = models.CharField("نام", max_length=200)
    slug = models.SlugField(unique=True, allow_unicode=True, blank=True)
    order = models.PositiveSmallIntegerField("ترتیب", default=0)
    icon = models.ImageField(
        "لوگوی دسته", upload_to="categories/", blank=True, help_text="اگر خالی باشد یک آیکن ساده روی رنگ دسته نشان داده می‌شود."
    )
    color = models.CharField(
        "رنگ دسته", max_length=7, default="#2f7bff",
        validators=[RegexValidator(r"^#[0-9a-fA-F]{6}$", "رنگ را به شکل #2f7bff وارد کنید.")],
    )

    class Meta:
        verbose_name = "دسته‌بندی"
        verbose_name_plural = "دسته‌بندی‌ها"
        ordering = ["order", "name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, "cat")
        super().save(*args, **kwargs)
        try:
            from django.core.cache import cache
            cache.delete("menu_categories")
        except Exception:
            pass

    def __str__(self):
        return self.name


class Product(models.Model):
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="products", verbose_name="دسته‌بندی"
    )
    name = models.CharField("نام کالا", max_length=200)
    slug = models.SlugField(unique=True, allow_unicode=True, blank=True)
    description = models.TextField("توضیحات (کپشن)", blank=True, help_text="هشتگ‌های داخل توضیحات با # خوانده و جستجو می‌شوند")
    hashtags = models.CharField(
        "هشتگ‌های اضافی", max_length=300, blank=True, default="",
        help_text="مثلاً #یخچال #سفید؛ برای جستجو بهتر است کلیدواژه‌های مرتبط را اینجا بنویسید",
    )
    brand = models.CharField("برند", max_length=60, blank=True, default="")
    specs = models.TextField("مشخصات", blank=True, default="", help_text="هر خط یک مشخصه، مثل «جنس: استیل»")
    price = models.PositiveIntegerField("قیمت (تومان)")
    discount_percent = models.PositiveSmallIntegerField(
        "درصد تخفیف", default=0, validators=[MaxValueValidator(90)], help_text="صفر یعنی بدون تخفیف (حداکثر ۹۰)"
    )
    discount_reason = models.CharField("دلیل تخفیف", max_length=120, blank=True, default="", help_text="به مشتری نشان داده می‌شود؛ مثلاً «حراج یلدا»")
    stock = models.PositiveIntegerField("تعداد موجودی", null=True, blank=True, help_text="خالی = بدون شمارش. با هر فروش خودکار کم می‌شود.")
    image = models.ImageField("تصویر اصلی", upload_to="products/", blank=True)
    in_stock = models.BooleanField("موجود است", default=True)
    is_active = models.BooleanField("نمایش در سایت", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "کالا"
        verbose_name_plural = "کالاها"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["is_active", "-created_at"], name="product_active_created"),
            models.Index(fields=["is_active", "category", "-created_at"], name="product_active_cat"),
            models.Index(fields=["is_active", "in_stock"], name="product_active_stock"),
            models.Index(fields=["brand"], name="product_brand"),
        ]

    @property
    def spec_rows(self):
        rows = [("برند", self.brand)] if self.brand else []
        for line in self.specs.splitlines():
            key, sep, value = line.partition(":")
            if sep and key.strip() and value.strip():
                rows.append((key.strip(), value.strip()))
        return rows

    @property
    def final_price(self):
        """قیمتی که مشتری می‌پردازد (پس از تخفیف)."""
        return self.price * (100 - self.discount_percent) // 100

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, "item")
        if self.stock is not None:
            self.in_stock = self.stock > 0
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField("تصویر", upload_to="products/gallery/")

    class Meta:
        verbose_name = "تصویر کالا"
        verbose_name_plural = "تصاویر کالا"


class Comment(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="comments")
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="comments")
    body = models.TextField("متن نظر", max_length=1000)
    is_approved = models.BooleanField("تأیید شده", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "نظر"
        verbose_name_plural = "نظرات"
        indexes = [
            models.Index(fields=["product", "is_approved"], name="comment_product_approved"),
        ]
        ordering = ["-created_at"]


class SupportMessage(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="support_messages")
    name = models.CharField("نام", max_length=100)
    phone = EncryptedTextField("شماره تماس")
    subject = models.CharField("موضوع", max_length=200)
    body = models.TextField("پیام")
    reply = models.TextField("پاسخ ادمین", blank=True)
    is_answered = models.BooleanField("پاسخ داده شده", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "پیام پشتیبانی"
        verbose_name_plural = "پیام‌های پشتیبانی"
        ordering = ["-created_at"]


class SiteSettings(models.Model):
    """تنظیمات یکتای سایت؛ همیشه یک سطر با pk=1 وجود دارد."""

    shop_name = models.CharField("نام فروشگاه", max_length=200, default="جهیزیه‌سرا و لوازم خانگی ندافیان")
    phone = models.CharField("تلفن تماس", max_length=20, blank=True)
    address = models.TextField("نشانی فروشگاه", blank=True)
    seller_national_id = models.CharField("شناسه ملی / کد ملی فروشنده", max_length=20, blank=True)
    seller_economic_code = models.CharField("شماره اقتصادی", max_length=20, blank=True)
    seller_registration_number = models.CharField("شماره ثبت / پروانه کسب", max_length=40, blank=True)
    seller_postal_code = models.CharField("کد پستی فروشگاه", max_length=10, blank=True)
    about = models.TextField("درباره ما", blank=True)
    purchase_rules = models.TextField("قوانین خرید", blank=True)
    shipping_rules = models.TextField("قوانین ارسال", blank=True)
    shipping_cost = models.PositiveIntegerField("هزینه ارسال (تومان)", default=0)
    free_shipping_from = models.PositiveIntegerField(
        "ارسال رایگان از مبلغ (تومان)", default=0, help_text="صفر یعنی ارسال رایگان نداریم"
    )
    show_bundles = models.BooleanField("نمایش دکمه پکیج‌ها در سایت", default=False)
    google_verification = models.CharField("کد تأیید سرچ کنسول", max_length=100, blank=True, help_text="فقط مقدار content از تگ google-site-verification")
    instagram_url = models.URLField("لینک اینستاگرام", blank=True, help_text="مثلاً https://instagram.com/نام_پیج")
    eitaa_url = models.URLField("لینک ایتا", blank=True, help_text="مثلاً https://eitaa.com/نام_کانال")
    telegram_url = models.URLField("لینک تلگرام", blank=True, help_text="مثلاً https://t.me/نام_کانال")
    whatsapp_url = models.URLField("لینک واتساپ", blank=True, help_text="مثلاً https://wa.me/989121234567")

    enamad_code = models.TextField(
        "کد نماد اعتماد (اینماد)", blank=True, help_text="کدی که از enamad.ir می‌گیرید را بدون تغییر بچسبانید"
    )
    payment_seal_code = models.TextField(
        "نماد درگاه پرداخت امن", blank=True, help_text="کد HTML نماد یا لینک صفحه اعتماد درگاه (https)"
    )

    def clean(self):
        for field in ("enamad_code", "payment_seal_code"):
            if getattr(self, field).strip() and not parse_seal(getattr(self, field)):
                raise ValidationError({field: "کد معتبر نیست؛ فقط کد یا لینک رسمی اینماد و زیبال پذیرفته می‌شود."})

    @property
    def enamad(self):
        return parse_seal(self.enamad_code)

    @property
    def payment_seal(self):
        return parse_seal(self.payment_seal_code)

    class Meta:
        verbose_name = "تنظیمات سایت"
        verbose_name_plural = "تنظیمات سایت"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)
        try:
            from django.core.cache import cache
            cache.delete("shop_settings")
        except Exception:
            pass

    def delete(self, *args, **kwargs):
        pass  # تنظیمات سایت قابل حذف نیست

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class Cart(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="cart")


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveSmallIntegerField(default=1)

    class Meta:
        unique_together = ("cart", "product")

    @property
    def line_total(self):
        return self.product.final_price * self.quantity


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار پرداخت"
        PAID = "paid", "پرداخت شده"
        PREPARING = "preparing", "در حال آماده‌سازی"
        SHIPPED = "shipped", "ارسال شده"
        CANCELLED = "cancelled", "لغو شده"

    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="orders")
    number = models.CharField(max_length=20, unique=True, editable=False)
    status = models.CharField("وضعیت", max_length=20, choices=Status.choices, default=Status.PENDING)
    # اطلاعات گیرنده به‌صورت رمزنگاری‌شده کپی می‌شود تا تغییر آدرس بعدی، سفارش قبلی را خراب نکند
    recipient_name = EncryptedTextField()
    phone = EncryptedTextField()
    email = EncryptedTextField(blank=True, default="")  # برای ارتباط فروشنده و خریدار
    province = EncryptedTextField()
    city = EncryptedTextField()
    street = EncryptedTextField()
    plate = EncryptedTextField()
    postal_code = EncryptedTextField()
    items_total = models.PositiveIntegerField(default=0)
    shipping_cost = models.PositiveIntegerField(default=0)
    total = models.PositiveIntegerField(default=0)
    discount_code = models.CharField("کد تخفیف", max_length=30, blank=True, default="")
    discount_amount = models.PositiveIntegerField("مبلغ تخفیف", default=0)
    discount_reason = models.CharField("دلیل تخفیف", max_length=120, blank=True, default="")
    stock_taken = models.BooleanField(default=False, editable=False)
    needs_review = models.BooleanField("نیاز به بررسی (تغییر قیمت یا موجودی)", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "سفارش"
        verbose_name_plural = "سفارش‌ها"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "-created_at"], name="order_user_created"),
            models.Index(fields=["status", "-created_at"], name="order_status_created"),
            models.Index(fields=["needs_review", "status"], name="order_review_status"),
        ]

    def save(self, *args, **kwargs):
        if not self.number:
            self.number = f"JS{timezone.now():%y%m%d}-{secrets.token_hex(3).upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.number


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True)
    product_name = models.CharField(max_length=200)
    unit_price = models.PositiveIntegerField()
    quantity = models.PositiveSmallIntegerField()

    class Meta:
        verbose_name = "قلم سفارش"
        verbose_name_plural = "اقلام سفارش"

    @property
    def line_total(self):
        return self.unit_price * self.quantity


class Payment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار"
        SUCCESS = "success", "موفق"
        FAILED = "failed", "ناموفق"

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="payments")
    authority = models.CharField(max_length=80, unique=True)
    ref_id = models.CharField(max_length=40, blank=True)
    amount = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField("زمان تأیید پرداخت", null=True, blank=True)

    class Meta:
        verbose_name = "پرداخت"
        verbose_name_plural = "پرداخت‌ها"
        indexes = [
            models.Index(fields=["order", "status"], name="payment_order_status"),
        ]


class Invoice(models.Model):
    """سند فروش داخلی با تصویر ثابت از اطلاعات معامله در زمان صدور.

    این سند به‌خودی‌خود صورتحساب الکترونیکی سامانه مؤدیان نیست.
    snapshot پس از صدور تغییر نمی‌کند و hash برای کشف دستکاری داده‌های ذخیره‌شده است.
    """
    order = models.OneToOneField(Order, on_delete=models.PROTECT, related_name="invoice")
    number = models.CharField(max_length=32, unique=True, editable=False)
    issued_at = models.DateTimeField(auto_now_add=True)
    snapshot = models.JSONField(default=dict, editable=False)
    integrity_hash = models.CharField(max_length=64, blank=True, editable=False)

    class Meta:
        verbose_name = "فاکتور"
        verbose_name_plural = "فاکتورها"
        ordering = ["-issued_at"]

    @staticmethod
    def _canonical_hash(payload):
        raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return hmac.new(settings.SECRET_KEY.encode("utf-8"), raw.encode("utf-8"), hashlib.sha256).hexdigest()

    def _make_snapshot(self):
        order = self.order
        shop = SiteSettings.load()
        payments = list(order.payments.filter(status=Payment.Status.SUCCESS).order_by("created_at"))
        payment = payments[-1] if payments else None
        lines = [{
            "name": item.product_name,
            "quantity": item.quantity,
            "unit_price_toman": item.unit_price,
            "line_total_toman": item.line_total,
        } for item in order.items.all().order_by("pk")]
        return {
            "schema": 1,
            "invoice_number": self.number,
            "order_number": order.number,
            "issued_at": timezone.now().isoformat(),
            "currency": "تومان",
            "seller": {
                "name": shop.shop_name, "phone": shop.phone, "address": shop.address,
                "national_id": shop.seller_national_id,
                "economic_code": shop.seller_economic_code,
                "registration_number": shop.seller_registration_number,
                "postal_code": shop.seller_postal_code,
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

    def save(self, *args, **kwargs):
        if self.pk:
            original = type(self).objects.filter(pk=self.pk).values("snapshot", "integrity_hash", "number", "order_id", "issued_at").first()
            if original and (self.snapshot != original["snapshot"] or self.integrity_hash != original["integrity_hash"] or self.number != original["number"] or self.order_id != original["order_id"] or self.issued_at != original["issued_at"]):
                raise ValidationError("فاکتور صادرشده قابل ویرایش نیست.")
        if not self.number:
            self.number = f"ND-{timezone.now():%y%m%d}-{secrets.token_hex(5).upper()}"
        if not self.snapshot:
            self.snapshot = self._make_snapshot()
            self.integrity_hash = self._canonical_hash(self.snapshot)
        super().save(*args, **kwargs)

    @property
    def integrity_valid(self):
        return bool(self.snapshot and self.integrity_hash and self._canonical_hash(self.snapshot) == self.integrity_hash)

    def __str__(self):
        return self.number


class DiscountCode(models.Model):
    code = models.CharField("کد", max_length=30, unique=True)
    percent = models.PositiveSmallIntegerField(
        "درصد تخفیف",
        validators=[MinValueValidator(1), MaxValueValidator(100)],
        help_text="از ۱ تا ۱۰۰؛ ۱۰۰ یعنی رایگان برای کالاهای مشمول",
    )
    # سازگاری با داده‌های قبلی: یک کالا
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, null=True, blank=True,
        verbose_name="فقط برای یک کالا (قدیمی)",
        help_text="ترجیحاً از فیلد «کالاهای مشمول» استفاده کنید. خالی = همه (اگر لیست کالا هم خالی باشد).",
    )
    products = models.ManyToManyField(
        Product, blank=True, related_name="discount_codes",
        verbose_name="کالاهای مشمول",
        help_text="خالی = همه کالاها (یا همان یک کالای فیلد قدیمی). چند کالا را می‌توانید انتخاب کنید.",
    )
    max_amount = models.PositiveIntegerField(
        "سقف مبلغ تخفیف (تومان)", null=True, blank=True,
        help_text="اگر پر شود، مبلغ تخفیف از این عدد بیشتر نمی‌شود. خالی = بدون سقف.",
    )
    reason = models.CharField("دلیل تخفیف", max_length=120, blank=True)
    is_active = models.BooleanField("فعال", default=True)
    expires_at = models.DateTimeField("تاریخ پایان", null=True, blank=True)
    max_uses = models.PositiveIntegerField("سقف استفاده", null=True, blank=True, help_text="خالی = نامحدود")
    used_count = models.PositiveIntegerField("دفعات استفاده‌شده", default=0, editable=False)

    class Meta:
        verbose_name = "کد تخفیف"
        verbose_name_plural = "کدهای تخفیف"

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def clean(self):
        self.code = self.code.strip().upper()
        if self.percent is not None and self.percent > 100:
            from django.core.exceptions import ValidationError
            raise ValidationError({"percent": "درصد تخفیف نمی‌تواند بیشتر از ۱۰۰ باشد."})

    @property
    def usable(self):
        return (self.is_active and (self.expires_at is None or self.expires_at > timezone.now())
                and (self.max_uses is None or self.used_count < self.max_uses))

    def _allowed_product_ids(self):
        """مجموعه pk کالاهای مشمول؛ None یعنی همه کالاها."""
        if self.pk:
            ids = list(self.products.values_list("pk", flat=True))
            if ids:
                return set(ids)
        if self.product_id:
            return {self.product_id}
        return None

    def amount_for(self, items):
        allowed = self._allowed_product_ids()
        base = sum(
            i.product.final_price * i.quantity
            for i in items
            if allowed is None or i.product_id in allowed
        )
        if base <= 0:
            return 0
        amount = base * self.percent // 100
        if self.max_amount is not None:
            amount = min(amount, self.max_amount)
        return amount

    def __str__(self):
        return self.code


class Bundle(models.Model):
    name = models.CharField("نام پکیج", max_length=200)
    slug = models.SlugField(unique=True, allow_unicode=True, blank=True)
    description = models.TextField("توضیحات", blank=True)
    percent = models.PositiveSmallIntegerField("درصد تخفیف پکیج", default=0, validators=[MaxValueValidator(90)])
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        verbose_name = "پکیج"
        verbose_name_plural = "پکیج‌ها"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, "set")
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

    @property
    def full_price(self):
        return sum(r.product.final_price * r.quantity for r in self.items.all())

    @property
    def price(self):
        return self.full_price - self.full_price * self.percent // 100

    @property
    def available(self):
        rows = self.items.all()
        return bool(rows) and all(
            r.product.is_active and r.product.in_stock and (r.product.stock is None or r.product.stock >= r.quantity)
            for r in rows)


class BundleItem(models.Model):
    bundle = models.ForeignKey(Bundle, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, verbose_name="کالا")
    quantity = models.PositiveSmallIntegerField("تعداد", default=1, validators=[MinValueValidator(1), MaxValueValidator(20)])

    class Meta:
        verbose_name = "کالای پکیج"
        verbose_name_plural = "کالاهای پکیج"
        unique_together = [("bundle", "product")]


class OrderStatusHistory(models.Model):
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="status_history")
    old_status = models.CharField("وضعیت قبلی", max_length=20, blank=True)
    new_status = models.CharField("وضعیت جدید", max_length=20, choices=Order.Status.choices)
    note = models.CharField("توضیحات", max_length=300, blank=True)
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="order_status_changes")
    created_at = models.DateTimeField("زمان تغییر", auto_now_add=True)
    sms_sent = models.BooleanField("پیامک ارسال شد", default=False)

    class Meta:
        verbose_name = "تاریخچه وضعیت سفارش"
        verbose_name_plural = "تاریخچه وضعیت سفارش‌ها"
        ordering = ["created_at", "pk"]


class ReturnRequest(models.Model):
    class Kind(models.TextChoices):
        RETURN = "return", "درخواست مرجوعی"
        COMPLAINT = "complaint", "شکایت"
    class Status(models.TextChoices):
        NEW = "new", "ثبت شده"
        REVIEW = "review", "در حال بررسی"
        ACCEPTED = "accepted", "پذیرفته شده"
        REJECTED = "rejected", "رد شده"
        CLOSED = "closed", "بسته شده"

    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="requests")
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="order_requests")
    kind = models.CharField("نوع درخواست", max_length=12, choices=Kind.choices)
    status = models.CharField("وضعیت", max_length=12, choices=Status.choices, default=Status.NEW)
    subject = models.CharField("موضوع", max_length=160)
    description = models.TextField("شرح درخواست", max_length=3000)
    admin_response = models.TextField("پاسخ فروشگاه", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "درخواست مرجوعی / شکایت"
        verbose_name_plural = "درخواست‌های مرجوعی و شکایت"
        ordering = ["-created_at"]


class AdminAuditLog(models.Model):
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="audit_events")
    action = models.CharField("عملیات", max_length=80)
    object_type = models.CharField("نوع رکورد", max_length=80, blank=True)
    object_id = models.CharField("شناسه رکورد", max_length=80, blank=True)
    details = models.JSONField("جزئیات", default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField("زمان", auto_now_add=True)

    class Meta:
        verbose_name = "گزارش فعالیت مدیر"
        verbose_name_plural = "گزارش فعالیت مدیران"
        ordering = ["-created_at"]

"""پنل مدیریت فارسی: سفارش‌ها، کالاها، موجودی، تنظیمات سایت، نظرات، پشتیبانی و کاربران."""
from django import forms
from django.conf import settings
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.core.cache import cache
from django.utils.html import format_html
from django.contrib import admin
from django.contrib.admin.models import LogEntry, ADDITION, CHANGE, DELETION
from django.db.models.signals import post_save
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth import authenticate
from django.core.files.uploadedfile import UploadedFile

from .crypto import keyed_hash
from .models import (Bundle, BundleItem, DiscountCode, 
    Address, Category, Comment, Invoice, Order, OrderItem, Payment, Product,
    ProductImage, SiteSettings, SupportMessage, User, OrderStatusHistory, ReturnRequest, AdminAuditLog,
)
from django import forms as django_forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponse
from django.db.models import Sum
from django.utils import timezone
from datetime import timedelta
from django.shortcuts import redirect, render
from django.urls import path

from . import import_rules, services, totp
from .utils import clean_uploaded_icon, clean_uploaded_image, normalize_phone
from .validators import normalize_digits


class AdminPhoneLoginForm(AdminAuthenticationForm):
    """ورود مدیر با نام کاربری (شماره موبایل) و رمز؛ شماره قبل از جستجو به هش تبدیل می‌شود."""

    otp_code = forms.CharField(
        label="کد دومرحله‌ای (برنامه Authenticator)", required=False, max_length=6,
        widget=forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "one-time-code", "dir": "ltr"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not settings.ADMIN_2FA_REQUIRED:
            del self.fields["otp_code"]
        self.fields["username"].label = "نام کاربری (شماره موبایل)"

    def clean(self):
        # USERNAME_FIELD مدل سفارشی «phone_hash» است.
        # هم phone_hash و هم username را می‌فرستیم تا ModelBackend و django-axes درست کار کنند.
        raw = self.cleaned_data.get("username", "")
        password = self.cleaned_data.get("password")
        phone = normalize_phone(raw)
        if not phone or not password:
            raise self.get_invalid_login_error()
        phone_h = keyed_hash(phone)
        # مقدار username را به شکل نرمال نگه می‌داریم تا axes با فیلد «username» لاگ کند
        self.cleaned_data["username"] = phone
        self.user_cache = authenticate(
            self.request,
            username=phone_h,          # سازگار با ModelBackend (آرگومان username)
            phone_hash=phone_h,        # سازگار با USERNAME_FIELD
            password=password,
        )
        if self.user_cache is None:
            raise self.get_invalid_login_error()
        self.confirm_login_allowed(self.user_cache)
        if not self.user_cache.is_staff:
            raise self.get_invalid_login_error()
        if settings.ADMIN_2FA_REQUIRED:
            self._check_second_factor(self.user_cache)
        return self.cleaned_data

    def _check_second_factor(self, user):
        if not user.totp_secret:
            # رمز درست بوده ولی کلید ساخته نشده؛ راه ساختن آن را بگو
            raise ValidationError("برای این مدیر کلید دومرحله‌ای ساخته نشده است. دستور create_admin را با --reset-2fa اجرا کنید.")
        key = f"totp_fail:{user.pk}"
        step = None
        if cache.get(key, 0) < 10:
            step = totp.matching_step(user.totp_secret, normalize_digits(self.cleaned_data.get("otp_code", "")))
        # به‌روزرسانی شرطی: کدی که یک بار مصرف شده دوباره پذیرفته نمی‌شود
        if step is None or not User.objects.filter(pk=user.pk, totp_last_step__lt=step).update(totp_last_step=step):
            cache.set(key, cache.get(key, 0) + 1, 600)
            # تا django-axes کد اشتباه را هم تلاش ناموفق حساب کند
            user_login_failed.send(
                sender=__name__, credentials={"username": self.cleaned_data.get("username")}, request=self.request
            )
            raise ValidationError("کد دومرحله‌ای نادرست یا منقضی است.")
        user.passed_2fa = True


def _remember_second_factor(sender, request, user, **kwargs):
    if getattr(user, "passed_2fa", False):
        request.session["admin_2fa"] = user.pk


user_logged_in.connect(_remember_second_factor, dispatch_uid="admin_2fa")


def _short_staff_session(sender, request, user, **kwargs):
    if user.is_staff:
        request.session.set_expiry(settings.ADMIN_SESSION_SECONDS)


user_logged_in.connect(_short_staff_session, dispatch_uid="staff_session")

def _audit_admin_login(sender, request, user, **kwargs):
    if user.is_staff:
        AdminAuditLog.objects.create(actor=user, action="admin.login", object_type="User", object_id=str(user.pk),
                                     ip_address=request.META.get("REMOTE_ADDR"))

user_logged_in.connect(_audit_admin_login, dispatch_uid="admin_login_audit")

def _capture_admin_log_entry(sender, instance, created, **kwargs):
    if not created:
        return
    action = {ADDITION: "admin.add", CHANGE: "admin.change", DELETION: "admin.delete"}.get(instance.action_flag, "admin.action")
    AdminAuditLog.objects.create(
        actor=User.objects.filter(pk=instance.user_id).first(), action=action,
        object_type=(instance.content_type.model if instance.content_type_id else ""),
        object_id=instance.object_id or "",
        details={"object": instance.object_repr[:200], "change": instance.change_message[:1000]},
    )

post_save.connect(_capture_admin_log_entry, sender=LogEntry, dispatch_uid="capture_admin_log_entry")
_base_has_permission = admin.site.has_permission


def _has_permission(request):
    """نشستی که از کد دومرحله‌ای رد نشده، حتی با حساب کارمند وارد پنل نمی‌شود."""
    if not _base_has_permission(request):
        return False
    return not settings.ADMIN_2FA_REQUIRED or request.session.get("admin_2fa") == request.user.pk


admin.site.has_permission = _has_permission
admin.site.login_form = AdminPhoneLoginForm
admin.site.login_template = "admin/login_2fa.html"
admin.site.site_header = "پنل مدیریت جهیزیه‌سرا و لوازم خانگی ندافیان"
admin.site.site_title = "مدیریت جهیزیه‌سرا"
admin.site.index_title = "خوش آمدید"


class ImageCleanMixin:
    """تصاویر آپلودی را قبل از ذخیره بررسی و بازسازی می‌کند."""

    def clean_image(self):
        image = self.cleaned_data.get("image")
        if isinstance(image, UploadedFile):
            return clean_uploaded_image(image)
        return image


class ProductImageForm(ImageCleanMixin, forms.ModelForm):
    class Meta:
        model = ProductImage
        fields = "__all__"


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    form = ProductImageForm
    extra = 1


class ProductForm(ImageCleanMixin, forms.ModelForm):
    class Meta:
        model = Product
        fields = "__all__"


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = "__all__"
        widgets = {"color": forms.TextInput(attrs={"type": "color"})}

    def clean_icon(self):
        icon = self.cleaned_data.get("icon")
        return clean_uploaded_icon(icon) if isinstance(icon, UploadedFile) else icon


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    form = CategoryForm
    list_display = ("name", "color", "order")
    list_editable = ("order",)
    exclude = ("slug",)


class ProductImportForm(django_forms.Form):
    file = django_forms.FileField(
        label="فایل اکسل (.xlsx) یا CSV",
        help_text="حداکثر ۲ مگابایت و ۱۰۰۰ ردیف. ردیف اول باید سرستون باشد.",
    )

    def clean_file(self):
        uploaded = self.cleaned_data["file"]
        if not uploaded.name.lower().endswith((".xlsx", ".csv")):
            raise ValidationError("فقط فایل .xlsx یا .csv پذیرفته می‌شود.")
        if uploaded.size > import_rules.MAX_FILE_BYTES:
            raise ValidationError("حجم فایل بیش از ۲ مگابایت است.")
        return uploaded


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    form = ProductForm
    change_list_template = "admin/core/product/change_list.html"
    list_display = ("thumb", "name", "category", "price", "discount_percent", "price_after_discount", "stock", "in_stock", "is_active")
    list_select_related = ("category",)
    list_per_page = 40
    list_display_links = ("thumb", "name")
    list_editable = ("in_stock", "is_active", "price", "discount_percent")  # تغییر سریع موجودی و قیمت از لیست
    list_filter = ("category", "brand", "in_stock", "is_active")
    search_fields = ("name", "description", "hashtags")
    exclude = ("slug",)
    inlines = [ProductImageInline]
    actions = ["set_in_stock", "set_out_of_stock"]

    @admin.display(description="قیمت پس از تخفیف")
    def price_after_discount(self, obj):
        return f"{obj.final_price:,}"

    @admin.display(description="عکس")
    def thumb(self, obj):
        return format_html('<img class="thumb" src="{}" alt="">', obj.image.url) if obj.image else "—"

    def get_urls(self):
        custom = [
            path("import-excel/", self.admin_site.admin_view(self.import_excel), name="core_product_import"),
            path("import-excel/template/", self.admin_site.admin_view(self.download_template), name="core_product_template"),
        ]
        return custom + super().get_urls()

    def import_excel(self, request):
        """ورود گروهی: مرحله ۱ پیش‌نمایش (بدون ذخیره)، مرحله ۲ ذخیره همه یا هیچ."""
        if not request.user.has_perm("core.add_product"):
            raise PermissionDenied
        form = ProductImportForm()
        items, errors = [], []

        if request.method == "POST" and request.POST.get("action") == "save":
            pending = request.session.pop("pending_products", None)
            if not pending:
                messages.error(request, "ابتدا فایل را انتخاب و پیش‌نمایش کنید.")
                return redirect("admin:core_product_import")
            if request.POST.get("update_prices") and not request.user.has_perm("core.change_product"):
                raise PermissionDenied
            try:
                count = services.save_products(pending, update_prices=bool(request.POST.get("update_prices")))
            except ValueError as exc:
                messages.error(request, str(exc))
                return redirect("admin:core_product_import")
            messages.success(request, f"{count} کالا با موفقیت ثبت شد.")
            return redirect("admin:core_product_changelist")

        if request.method == "POST":
            form = ProductImportForm(request.POST, request.FILES)
            if form.is_valid():
                uploaded = form.cleaned_data["file"]
                data = uploaded.read()
                try:
                    if uploaded.name.lower().endswith(".xlsx"):
                        rows = import_rules.parse_xlsx(data)
                    else:
                        rows = import_rules.parse_csv(data)
                except Exception:  # فایل خراب یا غیرقابل خواندن؛ پیام کاربرپسند می‌دهیم
                    rows, errors = [], ["فایل خوانده نشد. مطمئن شوید فایل سالم و در فرمت درست است."]
                if not errors:
                    items, errors = import_rules.validate_rows(rows)
                    if items and not errors:
                        request.session["pending_products"] = items
                    if not rows and not errors:
                        errors = ["هیچ ردیف کالایی در فایل پیدا نشد."]

        context = {
            **self.admin_site.each_context(request),
            "title": "ورود گروهی کالاها",
            "opts": self.model._meta,
            "form": form,
            "items": items,
            "errors": errors,
        }
        return render(request, "admin/core/product/import.html", context)

    def download_template(self, request):
        if not request.user.has_perm("core.add_product"):
            raise PermissionDenied
        response = HttpResponse(
            import_rules.build_template_xlsx(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="products-template.xlsx"'
        return response

    @admin.action(description="علامت‌گذاری به‌عنوان موجود", permissions=["change"])
    def set_in_stock(self, request, queryset):
        queryset.update(in_stock=True)

    @admin.action(description="علامت‌گذاری به‌عنوان ناموجود", permissions=["change"])
    def set_out_of_stock(self, request, queryset):
        queryset.update(in_stock=False)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("product_name", "unit_price", "quantity")
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False  # اقلام سفارش فقط از سبد خرید ساخته می‌شوند


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    readonly_fields = ("authority", "ref_id", "amount", "status", "created_at", "paid_at")
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False  # پرداخت فقط از درگاه ثبت می‌شود


class OrderStatusHistoryInline(admin.TabularInline):
    model = OrderStatusHistory
    extra = 0
    can_delete = False
    fields = ("old_status", "new_status", "actor", "note", "sms_sent", "created_at")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    def get_urls(self):
        custom = [path("sales-report/", self.admin_site.admin_view(self.sales_report), name="order_sales_report")]
        return custom + super().get_urls()

    def sales_report(self, request):
        today = timezone.localdate()
        paid = Order.objects.exclude(status=Order.Status.PENDING).exclude(status=Order.Status.CANCELLED)
        daily = paid.filter(created_at__date=today).aggregate(total=Sum("total"))["total"] or 0
        monthly = paid.filter(created_at__year=today.year, created_at__month=today.month).aggregate(total=Sum("total"))["total"] or 0
        yearly = paid.filter(created_at__year=today.year).aggregate(total=Sum("total"))["total"] or 0
        recent = list(paid.order_by("-created_at")[:500])
        if request.GET.get("format") == "xlsx":
            from openpyxl import Workbook
            from openpyxl.styles import Font
            from django.http import HttpResponse
            book = Workbook()
            sheet = book.active
            sheet.title = "گزارش فروش"
            sheet.append(["شماره سفارش", "وضعیت", "مبلغ (تومان)", "تاریخ ثبت"])
            for cell in sheet[1]: cell.font = Font(bold=True)
            for order in recent:
                sheet.append([order.number, order.get_status_display(), order.total, order.created_at.strftime("%Y-%m-%d %H:%M")])
            response = HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            response["Content-Disposition"] = 'attachment; filename="sales-report.xlsx"'
            book.save(response)
            return response
        return render(request, "admin/sales_report.html", {"title": "گزارش فروش", "today": today,
                      "daily": daily, "monthly": monthly, "yearly": yearly, "recent": recent[:30]})

    def save_model(self, request, obj, form, change):
        if change:
            old = Order.objects.get(pk=obj.pk)
            if old.status != obj.status:
                try:
                    # تنها مسیر تغییر وضعیت؛ تاریخچه، گزارش مدیر و پیامک را یکجا ثبت می‌کند.
                    services.update_order_status(old, obj.status, actor=request.user,
                                                 note="تغییر وضعیت از پنل مدیریت", request=request)
                except ValueError as exc:
                    obj.status = old.status
                    self.message_user(request, str(exc), level=messages.ERROR)
        super().save_model(request, obj, form, change)
        if obj.status == Order.Status.CANCELLED:
            services.restore_stock(obj)

    list_display = ("number", "recipient_name", "phone", "total", "status", "needs_review", "created_at")
    list_display_links = ("number",)
    list_editable = ("status",)
    list_filter = ("needs_review", "status", "created_at")
    list_per_page = 30
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
    show_full_result_count = False
    list_select_related = ("user",)
    search_fields = ("number",)  # نام و شماره رمزنگاری شده‌اند و قابل جستجوی مستقیم نیستند
    readonly_fields = (
        "number", "seller_invoice_link", "items_total", "shipping_cost", "total", "created_at",
        "recipient_name", "phone", "email", "province", "city", "street", "plate", "postal_code",
        "discount_code", "discount_amount", "discount_reason",
    )
    inlines = [OrderItemInline, PaymentInline, OrderStatusHistoryInline]
    actions = ["mark_pending", "mark_paid", "mark_preparing", "mark_shipped", "cancel_orders"]

    @admin.display(description="نسخه بایگانی فاکتور")
    def seller_invoice_link(self, obj):
        if not obj or not hasattr(obj, "invoice"):
            return "پس از پرداخت صادر می‌شود"
        from django.urls import reverse
        from django.utils.html import format_html
        url = reverse("seller_invoice", args=[obj.number])
        return format_html('<a href="{}" target="_blank" rel="noopener">مشاهده نسخه فروشنده</a>', url)


    @admin.action(description="بازگرداندن به: در انتظار پرداخت", permissions=["change"])
    def mark_pending(self, request, queryset):
        for order in queryset:
            try:
                services.update_order_status(order, Order.Status.PENDING, actor=request.user,
                                             note="بازگردانی وضعیت از پنل مدیریت", request=request)
            except ValueError as exc:
                self.message_user(request, f"{order.number}: {exc}", level=messages.WARNING)

    @admin.action(description="بازگرداندن به: پرداخت شده", permissions=["change"])
    def mark_paid(self, request, queryset):
        for order in queryset:
            try:
                services.update_order_status(order, Order.Status.PAID, actor=request.user,
                                             note="اصلاح وضعیت از پنل مدیریت", request=request)
            except ValueError as exc:
                self.message_user(request, f"{order.number}: {exc}", level=messages.WARNING)

    @admin.action(description="تغییر وضعیت به: در حال آماده‌سازی", permissions=["change"])
    def mark_preparing(self, request, queryset):
        for order in queryset:
            try:
                services.update_order_status(order, Order.Status.PREPARING, actor=request.user, request=request)
            except ValueError as exc:
                self.message_user(request, f"{order.number}: {exc}", level=messages.WARNING)

    @admin.action(description="تغییر وضعیت به: ارسال شده", permissions=["change"])
    def mark_shipped(self, request, queryset):
        for order in queryset:
            try:
                services.update_order_status(order, Order.Status.SHIPPED, actor=request.user, request=request)
            except ValueError as exc:
                self.message_user(request, f"{order.number}: {exc}", level=messages.WARNING)

    @admin.action(description="لغو سفارش‌های انتخابی", permissions=["change"])
    def cancel_orders(self, request, queryset):
        for order in queryset:
            try:
                services.update_order_status(order, Order.Status.CANCELLED, actor=request.user, request=request)
            except ValueError as exc:
                self.message_user(request, f"{order.number}: {exc}", level=messages.WARNING)


@admin.register(DiscountCode)
class DiscountCodeAdmin(admin.ModelAdmin):
    list_display = ("code", "percent", "max_amount", "product_summary", "reason", "used_count", "max_uses", "expires_at", "is_active")
    list_editable = ("is_active",)
    search_fields = ("code", "reason")
    autocomplete_fields = ("product",)
    filter_horizontal = ("products",)
    fieldsets = (
        (None, {
            "fields": ("code", "percent", "max_amount", "reason", "is_active"),
            "description": "درصد تا ۱۰۰٪ مجاز است. سقف مبلغ تخفیف اختیاری است.",
        }),
        ("کالاهای مشمول", {
            "fields": ("products", "product"),
            "description": "اگر «کالاهای مشمول» خالی باشد و کالای قدیمی هم خالی باشد، کد برای همه کالاها اعمال می‌شود.",
        }),
        ("محدودیت‌ها", {
            "fields": ("expires_at", "max_uses", "used_count"),
        }),
    )
    readonly_fields = ("used_count",)

    @admin.display(description="کالاها")
    def product_summary(self, obj):
        names = list(obj.products.values_list("name", flat=True)[:3])
        if names:
            extra = obj.products.count() - len(names)
            text = "، ".join(names)
            return text + (f" و {extra} مورد دیگر" if extra > 0 else "")
        if obj.product_id:
            return obj.product.name
        return "همه کالاها"


class BundleItemInline(admin.TabularInline):
    model = BundleItem
    extra = 3
    autocomplete_fields = ("product",)


@admin.register(Bundle)
class BundleAdmin(admin.ModelAdmin):
    list_display = ("name", "percent", "is_active")
    list_editable = ("percent", "is_active")
    exclude = ("slug",)
    inlines = [BundleItemInline]


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ("number", "order", "issued_at", "integrity_valid")
    list_per_page = 30
    date_hierarchy = "issued_at"
    ordering = ("-issued_at",)
    search_fields = ("number", "order__number")
    readonly_fields = ("number", "issued_at", "snapshot", "integrity_hash", "integrity_valid")

    def has_delete_permission(self, request, obj=None):
        return False  # فاکتور صادرشده حذف نمی‌شود

    def has_add_permission(self, request):
        return False  # فاکتور فقط پس از پرداخت ساخته می‌شود

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("product", "user", "is_approved", "created_at")
    list_editable = ("is_approved",)
    list_filter = ("is_approved",)
    actions = ["approve"]

    @admin.action(description="تأیید نظرات انتخابی", permissions=["change"])
    def approve(self, request, queryset):
        queryset.update(is_approved=True)


@admin.register(SupportMessage)
class SupportMessageAdmin(admin.ModelAdmin):
    list_display = ("subject", "name", "is_answered", "created_at")
    list_per_page = 30
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
    list_filter = ("is_answered",)
    readonly_fields = ("name", "phone", "subject", "body", "created_at", "user")
    fields = ("name", "phone", "subject", "body", "created_at", "reply", "is_answered")

    def save_model(self, request, obj, form, change):
        # وقتی ادمین پاسخ می‌نویسد، پیام به‌عنوان پاسخ داده شده علامت می‌خورد
        if obj.reply:
            obj.is_answered = True
        super().save_model(request, obj, form, change)


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    fieldsets = (
        ("پکیج‌ها", {"fields": ("show_bundles",)}),
        ("گوگل", {"fields": ("google_verification",)}),
        ("اطلاعات فروشگاه", {"fields": ("shop_name", "phone", "address", "about")}),
        ("اطلاعات هویتی و مالی فروشنده", {"fields": ("seller_national_id", "seller_economic_code", "seller_registration_number", "seller_postal_code"), "description": "این اطلاعات فقط پس از تطبیق با مدارک واقعی فروشنده تکمیل شوند."}),
        ("قوانین", {"fields": ("purchase_rules", "shipping_rules")}),
        ("نمادهای اعتماد", {"fields": ("enamad_code", "payment_seal_code")}),
        ("ارسال", {"fields": ("shipping_cost", "free_shipping_from")}),
        ("شبکه‌های اجتماعی", {"fields": ("instagram_url", "telegram_url", "whatsapp_url", "eitaa_url")}),
    )

    def has_add_permission(self, request):
        return not SiteSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


class AddressInline(admin.TabularInline):
    model = Address
    extra = 0


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("username", "full_name", "email", "is_active", "is_staff", "date_joined", "deleted_at")
    list_filter = ("is_active", "is_staff")
    search_fields = ()  # فیلدهای رمزنگاری‌شده قابل جستجوی مستقیم نیستند
    readonly_fields = ("username", "date_joined", "deleted_at", "last_login")
    # شماره فقط از طریق ورود ثبت می‌شود؛ هش آن هرگز نمایش داده نمی‌شود
    exclude = ("password", "phone", "phone_hash", "totp_secret", "totp_last_step")

    @admin.display(description="نام کاربری (شماره موبایل)")
    def username(self, obj):
        return obj.phone or "—"
    inlines = [AddressInline]
    actions = ["soft_delete_accounts"]

    def get_readonly_fields(self, request, obj=None):
        fields = super().get_readonly_fields(request, obj)
        if not request.user.is_superuser:  # کارمند نباید دسترسی خودش را بالا ببرد
            fields = (*fields, "is_staff", "is_superuser", "groups", "user_permissions")
        return fields

    def has_change_permission(self, request, obj=None):
        # کارمند نمی‌تواند حساب مدیر کل یا کارمند دیگر را تغییر دهد
        other_staff = obj is not None and (obj.is_superuser or (obj.is_staff and obj.pk != request.user.pk))
        if other_staff and not request.user.is_superuser:
            return False
        return super().has_change_permission(request, obj)

    def has_add_permission(self, request):
        return False  # کاربر فقط از مسیر ورود ساخته می‌شود

    def has_delete_permission(self, request, obj=None):
        return False  # حذف واقعی برای حفظ سفارش‌ها ممنوع است؛ از اکشن حذف نرم استفاده کنید

    @admin.action(description="حذف نرم حساب (سفارش‌ها و فاکتورها حفظ می‌شوند)", permissions=["change"])
    def soft_delete_accounts(self, request, queryset):
        users = queryset.exclude(is_superuser=True)
        if not request.user.is_superuser:
            users = users.exclude(is_staff=True)
        for user in users:
            user.soft_delete()


@admin.register(OrderStatusHistory)
class OrderStatusHistoryAdmin(admin.ModelAdmin):
    list_display = ("order", "old_status", "new_status", "actor", "sms_sent", "created_at")
    list_per_page = 40
    ordering = ("-created_at",)

    def has_module_permission(self, request):
        # فقط از داخل صفحه سفارش دیده شود؛ منوی اصلی خلوت می‌ماند
        return False
    list_filter = ("new_status", "sms_sent", "created_at")
    search_fields = ("order__number",)
    readonly_fields = tuple(f.name for f in OrderStatusHistory._meta.fields)
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False

@admin.register(ReturnRequest)
class ReturnRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "order", "kind", "status", "subject", "created_at")
    list_filter = ("kind", "status", "created_at")
    list_per_page = 30
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
    search_fields = ("subject", "order__number")
    list_filter = ("kind", "status", "created_at")
    search_fields = ("order__number", "subject")
    readonly_fields = ("order", "user", "kind", "subject", "description", "created_at")


@admin.register(AdminAuditLog)
class AdminAuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "actor", "action", "object_type", "object_id", "ip_address")
    list_filter = ("action", "created_at")
    list_per_page = 40
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
    show_full_result_count = False
    list_filter = ("action", "created_at")
    search_fields = ("action", "object_type", "object_id")
    readonly_fields = tuple(f.name for f in AdminAuditLog._meta.fields)
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False

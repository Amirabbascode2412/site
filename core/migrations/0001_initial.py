"""مهاجرت اولیه اپ core: ساخت همه جدول‌های فروشگاه (کاربر، آدرس، کالا، سفارش، فاکتور و ...)."""
import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models

import core.models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.CreateModel(
            name="User",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("password", models.CharField(max_length=128, verbose_name="password")),
                ("last_login", models.DateTimeField(blank=True, null=True, verbose_name="last login")),
                ("is_superuser", models.BooleanField(default=False, help_text="Designates that this user has all permissions without explicitly assigning them.", verbose_name="superuser status")),
                ("phone_hash", models.CharField(max_length=64, unique=True)),
                ("phone", core.models.EncryptedTextField(blank=True)),
                ("first_name", core.models.EncryptedTextField(blank=True)),
                ("last_name", core.models.EncryptedTextField(blank=True)),
                ("is_active", models.BooleanField(default=True)),
                ("is_staff", models.BooleanField(default=False)),
                ("date_joined", models.DateTimeField(default=django.utils.timezone.now)),
                ("deleted_at", models.DateTimeField(blank=True, null=True)),
                ("groups", models.ManyToManyField(blank=True, help_text="The groups this user belongs to. A user will get all permissions granted to each of their groups.", related_name="user_set", related_query_name="user", to="auth.group", verbose_name="groups")),
                ("user_permissions", models.ManyToManyField(blank=True, help_text="Specific permissions for this user.", related_name="user_set", related_query_name="user", to="auth.permission", verbose_name="user permissions")),
            ],
            options={"verbose_name": "کاربر", "verbose_name_plural": "کاربران"},
        ),
        migrations.CreateModel(
            name="Address",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("province", core.models.EncryptedTextField()),
                ("city", core.models.EncryptedTextField()),
                ("street", core.models.EncryptedTextField()),
                ("plate", core.models.EncryptedTextField()),
                ("postal_code", core.models.EncryptedTextField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="addresses", to=settings.AUTH_USER_MODEL)),
            ],
            options={"verbose_name": "آدرس", "verbose_name_plural": "آدرس‌ها"},
        ),
        migrations.CreateModel(
            name="OTPCode",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("phone_hash", models.CharField(db_index=True, max_length=64)),
                ("ip", models.GenericIPAddressField(blank=True, null=True)),
                ("code_hash", models.CharField(max_length=64)),
                ("attempts", models.PositiveSmallIntegerField(default=0)),
                ("used", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"verbose_name": "کد ورود", "verbose_name_plural": "کدهای ورود"},
        ),
        migrations.CreateModel(
            name="Category",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=200, verbose_name="نام")),
                ("slug", models.SlugField(allow_unicode=True, blank=True, unique=True)),
                ("order", models.PositiveSmallIntegerField(default=0, verbose_name="ترتیب")),
            ],
            options={"verbose_name": "دسته‌بندی", "verbose_name_plural": "دسته‌بندی‌ها", "ordering": ["order", "name"]},
        ),
        migrations.CreateModel(
            name="Product",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=200, verbose_name="نام کالا")),
                ("slug", models.SlugField(allow_unicode=True, blank=True, unique=True)),
                ("description", models.TextField(blank=True, verbose_name="توضیحات")),
                ("price", models.PositiveIntegerField(verbose_name="قیمت (تومان)")),
                ("image", models.ImageField(blank=True, upload_to="products/", verbose_name="تصویر اصلی")),
                ("in_stock", models.BooleanField(default=True, verbose_name="موجود است")),
                ("is_active", models.BooleanField(default=True, verbose_name="نمایش در سایت")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("category", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="products", to="core.category", verbose_name="دسته‌بندی")),
            ],
            options={"verbose_name": "کالا", "verbose_name_plural": "کالاها", "ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="ProductImage",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("image", models.ImageField(upload_to="products/gallery/", verbose_name="تصویر")),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="images", to="core.product")),
            ],
            options={"verbose_name": "تصویر کالا", "verbose_name_plural": "تصاویر کالا"},
        ),
        migrations.CreateModel(
            name="Comment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("body", models.TextField(max_length=1000, verbose_name="متن نظر")),
                ("is_approved", models.BooleanField(default=False, verbose_name="تأیید شده")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="comments", to="core.product")),
                ("user", models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="comments", to=settings.AUTH_USER_MODEL)),
            ],
            options={"verbose_name": "نظر", "verbose_name_plural": "نظرات", "ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="SupportMessage",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=100, verbose_name="نام")),
                ("phone", core.models.EncryptedTextField(verbose_name="شماره تماس")),
                ("subject", models.CharField(max_length=200, verbose_name="موضوع")),
                ("body", models.TextField(verbose_name="پیام")),
                ("reply", models.TextField(blank=True, verbose_name="پاسخ ادمین")),
                ("is_answered", models.BooleanField(default=False, verbose_name="پاسخ داده شده")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("user", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="support_messages", to=settings.AUTH_USER_MODEL)),
            ],
            options={"verbose_name": "پیام پشتیبانی", "verbose_name_plural": "پیام‌های پشتیبانی", "ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="SiteSettings",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("shop_name", models.CharField(default="جهیزیه‌سرا و لوازم خانگی ندافیان", max_length=200, verbose_name="نام فروشگاه")),
                ("phone", models.CharField(blank=True, max_length=20, verbose_name="تلفن تماس")),
                ("address", models.TextField(blank=True, verbose_name="نشانی فروشگاه")),
                ("about", models.TextField(blank=True, verbose_name="درباره ما")),
                ("purchase_rules", models.TextField(blank=True, verbose_name="قوانین خرید")),
                ("shipping_rules", models.TextField(blank=True, verbose_name="قوانین ارسال")),
                ("shipping_cost", models.PositiveIntegerField(default=0, verbose_name="هزینه ارسال (تومان)")),
                ("free_shipping_from", models.PositiveIntegerField(default=0, help_text="صفر یعنی ارسال رایگان نداریم", verbose_name="ارسال رایگان از مبلغ (تومان)")),
            ],
            options={"verbose_name": "تنظیمات سایت", "verbose_name_plural": "تنظیمات سایت"},
        ),
        migrations.CreateModel(
            name="Cart",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("user", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="cart", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="CartItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("quantity", models.PositiveSmallIntegerField(default=1)),
                ("cart", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="items", to="core.cart")),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="core.product")),
            ],
            options={"unique_together": {("cart", "product")}},
        ),
        migrations.CreateModel(
            name="Order",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("number", models.CharField(editable=False, max_length=20, unique=True)),
                ("status", models.CharField(choices=[("pending", "در انتظار پرداخت"), ("paid", "پرداخت شده"), ("preparing", "در حال آماده‌سازی"), ("shipped", "ارسال شده"), ("cancelled", "لغو شده")], default="pending", max_length=20, verbose_name="وضعیت")),
                ("recipient_name", core.models.EncryptedTextField()),
                ("phone", core.models.EncryptedTextField()),
                ("province", core.models.EncryptedTextField()),
                ("city", core.models.EncryptedTextField()),
                ("street", core.models.EncryptedTextField()),
                ("plate", core.models.EncryptedTextField()),
                ("postal_code", core.models.EncryptedTextField()),
                ("items_total", models.PositiveIntegerField(default=0)),
                ("shipping_cost", models.PositiveIntegerField(default=0)),
                ("total", models.PositiveIntegerField(default=0)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("user", models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="orders", to=settings.AUTH_USER_MODEL)),
            ],
            options={"verbose_name": "سفارش", "verbose_name_plural": "سفارش‌ها", "ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="OrderItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("product_name", models.CharField(max_length=200)),
                ("unit_price", models.PositiveIntegerField()),
                ("quantity", models.PositiveSmallIntegerField()),
                ("order", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="items", to="core.order")),
                ("product", models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, to="core.product")),
            ],
            options={"verbose_name": "قلم سفارش", "verbose_name_plural": "اقلام سفارش"},
        ),
        migrations.CreateModel(
            name="Payment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("authority", models.CharField(max_length=80, unique=True)),
                ("ref_id", models.CharField(blank=True, max_length=40)),
                ("amount", models.PositiveIntegerField()),
                ("status", models.CharField(choices=[("pending", "در انتظار"), ("success", "موفق"), ("failed", "ناموفق")], default="pending", max_length=20)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("order", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="payments", to="core.order")),
            ],
            options={"verbose_name": "پرداخت", "verbose_name_plural": "پرداخت‌ها"},
        ),
        migrations.CreateModel(
            name="Invoice",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("number", models.CharField(editable=False, max_length=24, unique=True)),
                ("issued_at", models.DateTimeField(auto_now_add=True)),
                ("order", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="invoice", to="core.order")),
            ],
            options={"verbose_name": "فاکتور", "verbose_name_plural": "فاکتورها"},
        ),
    ]

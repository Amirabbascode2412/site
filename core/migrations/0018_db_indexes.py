from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0017_remove_invoice_adjustment"),
    ]

    operations = [
        migrations.AddIndex(
            model_name="otpcode",
            index=models.Index(fields=["phone_hash", "-created_at"], name="otp_phone_created"),
        ),
        migrations.AddIndex(
            model_name="otpcode",
            index=models.Index(fields=["ip", "-created_at"], name="otp_ip_created"),
        ),
        migrations.AddIndex(
            model_name="otpcode",
            index=models.Index(fields=["created_at"], name="otp_created"),
        ),
        migrations.AddIndex(
            model_name="product",
            index=models.Index(fields=["is_active", "-created_at"], name="product_active_created"),
        ),
        migrations.AddIndex(
            model_name="product",
            index=models.Index(fields=["is_active", "category", "-created_at"], name="product_active_cat"),
        ),
        migrations.AddIndex(
            model_name="product",
            index=models.Index(fields=["is_active", "in_stock"], name="product_active_stock"),
        ),
        migrations.AddIndex(
            model_name="product",
            index=models.Index(fields=["brand"], name="product_brand"),
        ),
        migrations.AddIndex(
            model_name="comment",
            index=models.Index(fields=["product", "is_approved"], name="comment_product_approved"),
        ),
        migrations.AddIndex(
            model_name="order",
            index=models.Index(fields=["user", "-created_at"], name="order_user_created"),
        ),
        migrations.AddIndex(
            model_name="order",
            index=models.Index(fields=["status", "-created_at"], name="order_status_created"),
        ),
        migrations.AddIndex(
            model_name="order",
            index=models.Index(fields=["needs_review", "status"], name="order_review_status"),
        ),
        migrations.AddIndex(
            model_name="payment",
            index=models.Index(fields=["order", "status"], name="payment_order_status"),
        ),
    ]

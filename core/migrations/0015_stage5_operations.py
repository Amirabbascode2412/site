from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def seed_status_history(apps, schema_editor):
    Order = apps.get_model('core', 'Order')
    History = apps.get_model('core', 'OrderStatusHistory')
    for order in Order.objects.all().iterator():
        History.objects.create(order_id=order.pk, old_status='', new_status=order.status,
                               note='وضعیت هنگام ارتقای مرحله پنجم')


class Migration(migrations.Migration):
    dependencies = [('core', '0014_invoice_snapshots')]
    operations = [
        migrations.CreateModel(name='OrderStatusHistory', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('old_status', models.CharField(blank=True, max_length=20, verbose_name='وضعیت قبلی')),
            ('new_status', models.CharField(choices=[('pending','در انتظار پرداخت'),('paid','پرداخت شده'),('preparing','در حال آماده‌سازی'),('shipped','ارسال شده'),('cancelled','لغو شده')], max_length=20, verbose_name='وضعیت جدید')),
            ('note', models.CharField(blank=True, max_length=300, verbose_name='توضیحات')),
            ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='زمان تغییر')),
            ('sms_sent', models.BooleanField(default=False, verbose_name='پیامک ارسال شد')),
            ('actor', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='order_status_changes', to=settings.AUTH_USER_MODEL)),
            ('order', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='status_history', to='core.order')),
        ], options={'verbose_name':'تاریخچه وضعیت سفارش','verbose_name_plural':'تاریخچه وضعیت سفارش‌ها','ordering':['created_at','pk']}),
        migrations.CreateModel(name='ReturnRequest', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('kind', models.CharField(choices=[('return','درخواست مرجوعی'),('complaint','شکایت')], max_length=12, verbose_name='نوع درخواست')),
            ('status', models.CharField(choices=[('new','ثبت شده'),('review','در حال بررسی'),('accepted','پذیرفته شده'),('rejected','رد شده'),('closed','بسته شده')], default='new', max_length=12, verbose_name='وضعیت')),
            ('subject', models.CharField(max_length=160, verbose_name='موضوع')),
            ('description', models.TextField(max_length=3000, verbose_name='شرح درخواست')),
            ('admin_response', models.TextField(blank=True, verbose_name='پاسخ فروشگاه')),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('updated_at', models.DateTimeField(auto_now=True)),
            ('order', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='requests', to='core.order')),
            ('user', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='order_requests', to=settings.AUTH_USER_MODEL)),
        ], options={'verbose_name':'درخواست مرجوعی / شکایت','verbose_name_plural':'درخواست‌های مرجوعی و شکایت','ordering':['-created_at']}),
        migrations.CreateModel(name='InvoiceAdjustment', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('kind', models.CharField(choices=[('correction','سند اصلاحی'),('void','سند ابطال')], max_length=12, verbose_name='نوع سند')),
            ('reason', models.TextField(max_length=1000, verbose_name='علت')),
            ('amount_delta', models.BigIntegerField(default=0, help_text='برای ابطال صفر وارد کنید؛ مبلغ فاکتور اصلی دست‌نخورده می‌ماند.', verbose_name='تغییر مبلغ (تومان)')),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('created_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='invoice_adjustments', to=settings.AUTH_USER_MODEL)),
            ('invoice', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='adjustments', to='core.invoice')),
        ], options={'verbose_name':'سند اصلاحی / ابطال','verbose_name_plural':'اسناد اصلاحی و ابطال','ordering':['-created_at']}),
        migrations.CreateModel(name='AdminAuditLog', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('action', models.CharField(max_length=80, verbose_name='عملیات')),
            ('object_type', models.CharField(blank=True, max_length=80, verbose_name='نوع رکورد')),
            ('object_id', models.CharField(blank=True, max_length=80, verbose_name='شناسه رکورد')),
            ('details', models.JSONField(blank=True, default=dict, verbose_name='جزئیات')),
            ('ip_address', models.GenericIPAddressField(blank=True, null=True)),
            ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='زمان')),
            ('actor', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='audit_events', to=settings.AUTH_USER_MODEL)),
        ], options={'verbose_name':'گزارش فعالیت مدیر','verbose_name_plural':'گزارش فعالیت مدیران','ordering':['-created_at']}),
        migrations.RunPython(seed_status_history, migrations.RunPython.noop),
    ]

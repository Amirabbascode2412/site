# به‌روزرسانی امنیتی و بهینه‌سازی — ۱۴۰۴/۱۰/۱۰

## امنیت
- کوکی نشست و CSRF با SameSite=Lax و نام اختصاصی
- CSRF cookie با HttpOnly
- HSTS Preload در production
- محدودیت نرخ تلاش کد OTP بر اساس IP
- بستن پرداخت‌های PENDING قبلی هنگام شروع پرداخت جدید (جلوگیری از چند authority)
- بهبود قفل django-axes برای ترکیب username+IP
- دکمه چاپ فاکتور بدون inline script (سازگار با CSP)
- لاگ‌گیری رخدادهای امنیتی

## ظاهر و بهینه‌سازی
- CSS پیگیری سفارش و فاکتور به فایل جدا (`order_tracking.css`, `invoice.css`)
- فاکتور با لوگوی مربعی `icon.svg` (دیگر بنر عریض خراب‌کننده layout نیست)
- دکمه «ثبت درخواست» حرفه‌ای و تمیز
- یکسان‌سازی پالت رنگ با style.css اصلی
- حذف importهای تکراری در views.py

## نصب
1. فایل‌ها را روی پروژه کپی کنید
2. `python manage.py collectstatic --noinput`
3. سرویس gunicorn/nginx را ری‌استارت کنید

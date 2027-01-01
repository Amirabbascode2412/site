# نصب سریع (Ubuntu)

1. رکورد A دامنه (و `www`) را به IP سرور وصل کنید.
2. `release.zip` را روی سرور باز کنید و در همان پوشه: `sudo bash deploy/install.sh example.ir you@email.com`
3. در `/srv/jahizsara/.env` کلید کاوه‌نگار و کد پذیرنده زیبال را بگذارید، سپس `sudo systemctl restart jahizsara`.

انتقال داده‌های فعلی: روی ویندوز `python manage.py full_backup`، فایل `full-*.bin` را به سرور ببرید و:
`sudo -u jahizsara venv/bin/python manage.py restore_backup /tmp/full-....bin --yes --key کلید_ویندوز`

---

# استقرار روی VPS (Ubuntu 22.04)

1. **آماده‌سازی سرور**
   ```bash
   sudo apt update && sudo apt install -y python3-venv python3-dev postgresql nginx certbot python3-certbot-nginx git
   sudo adduser --system --group --home /srv/jahizsara jahizsara
   ```
2. **دیتابیس PostgreSQL**
   ```bash
   sudo -u postgres psql -c "CREATE USER jahizsara WITH PASSWORD 'رمز-قوی';"
   sudo -u postgres psql -c "CREATE DATABASE jahizsara OWNER jahizsara;"
   ```
3. **کد و محیط پایتون**: فایل‌های پروژه را به `/srv/jahizsara` ببرید، سپس:
   ```bash
   cd /srv/jahizsara && python3 -m venv venv && . venv/bin/activate
   pip install -r requirements.txt
   cp .env.example .env   # و مقادیر واقعی را بگذارید؛ کلید Fernet را با دستور داخل فایل بسازید
   python manage.py migrate
   python manage.py collectstatic --noinput
   python manage.py create_admin --phone 09xxxxxxxxx --password "رمز-قوی"
   ```
   سپس دسترسی فایل‌ها را محدود کنید:
   ```bash
   sudo chown -R jahizsara:jahizsara /srv/jahizsara && sudo chmod 600 /srv/jahizsara/.env
   sudo install -d -o jahizsara -g jahizsara -m 700 /var/backups/jahizsara
   ```
4. **سرویس**: `deploy/jahizsara.service` را در `/etc/systemd/system/` کپی و اجرا کنید:
   `sudo systemctl enable --now jahizsara`
5. **Nginx**: `deploy/nginx.conf` را در `/etc/nginx/sites-available/jahizsara` بگذارید، لینک کنید و `sudo nginx -t && sudo systemctl reload nginx`.
6. **SSL**: `sudo certbot --nginx -d example.ir -d www.example.ir`
   ورود دومرحله‌ای پنل خاموش است؛ رمز مدیر بلند و غیرتکراری باشد.
7. **بکاپ**: `deploy/crontab.txt` را با `sudo crontab -u jahizsara -e` اضافه کنید. فایل `/srv/jahizsara/.backup_pass` (با مالک jahizsara) را با دسترسی ۶۰۰ بسازید و رمز را جای امنی نگه دارید.
   بکاپ‌ها باید **حتماً** به فضای خارج از سرور (rclone به فضای ابری یا VPS دوم) منتقل شوند؛ بکاپ روی همان سرور در برابر حذف یا خرابی سرور محافظت نمی‌کند.
8. **کلید Fernet را جداگانه و امن نگه دارید** (مثلاً در مدیر رمز). بدون آن داده رمزنگاری‌شده و بکاپ‌ها قابل بازیابی نیستند.

## راه‌اندازی درگاه و پیامک
- کاوه‌نگار: کلید API را در `.env` بگذارید و قالب OTP را در پنل کاوه‌نگار با یک پارامتر `token` تأیید کنید، سپس `SMS_BACKEND=kavenegar`.
- زیبال: پس از تأیید پذیرندگی، `ZIBAL_MERCHANT` (کد پذیرنده واقعی) و `ZIBAL_SANDBOX=0` را در `.env` بگذارید. آدرس بازگشت `SITE_URL/pay/callback/` است.

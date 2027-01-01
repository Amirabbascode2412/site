#!/usr/bin/env bash
# نصب خودکار روی Ubuntu 22.04/24.04 ــ از پوشه پروژه: sudo bash deploy/install.sh example.ir you@email.com
set -euo pipefail
umask 022

DOMAIN="${1:-}"
EMAIL="${2:-}"
[[ $EUID -eq 0 ]] || { echo "با sudo اجرا کنید."; exit 1; }
[[ $DOMAIN =~ ^[a-z0-9.-]+\.[a-z]{2,}$ && $EMAIL == *@* ]] || { echo "نمونه: sudo bash deploy/install.sh example.ir you@email.com"; exit 1; }
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP=/srv/jahizsara
BACKUPS=/var/backups/jahizsara

apt-get update
apt-get install -y python3-venv postgresql nginx certbot python3-certbot-nginx rsync ufw openssl

id jahizsara &>/dev/null || adduser --system --group --home "$APP" jahizsara
mkdir -p "$APP"
rsync -a --exclude .env --exclude '*.sqlite3' --exclude media --exclude venv --exclude __pycache__ \
  --exclude backups --exclude '*.zip' --exclude '*.txt' "$SRC"/ "$APP"/
cp "$SRC/requirements.txt" "$APP/"
mkdir -p "$APP/media" "$APP/staticfiles"
install -d -o jahizsara -g jahizsara -m 700 "$BACKUPS"

[[ -d $APP/venv ]] || python3 -m venv "$APP/venv"
"$APP/venv/bin/pip" install --upgrade pip
"$APP/venv/bin/pip" install -r "$APP/requirements.txt"

# تنظیمات پیش‌فرض امن؛ فایل موجود هرگز بازنویسی نمی‌شود
if [[ ! -f $APP/.env ]]; then
  HOSTS="$DOMAIN,www.$DOMAIN"
  cat > "$APP/.env" <<EOF
DJANGO_DEBUG=0
DJANGO_SECRET_KEY=$(openssl rand -hex 32)
FIELD_ENCRYPTION_KEY=$("$APP/venv/bin/python" -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())")
DJANGO_ALLOWED_HOSTS=$HOSTS
SITE_URL=https://$DOMAIN
CSRF_TRUSTED_ORIGINS=https://$DOMAIN,https://www.$DOMAIN
ADMIN_URL=panel-$(openssl rand -hex 4)/
ADMIN_2FA_REQUIRED=1
POSTGRES_DB=jahizsara
POSTGRES_USER=jahizsara
POSTGRES_PASSWORD=$(openssl rand -hex 24)
POSTGRES_HOST=localhost
SMS_BACKEND=kavenegar
KAVENEGAR_API_KEY=
KAVENEGAR_TEMPLATE=otp
ZARINPAL_MERCHANT_ID=
ZARINPAL_SANDBOX=0
BACKUP_DIR=$BACKUPS
BACKUP_KEEP=12
EOF
fi
chown -R jahizsara:jahizsara "$APP"
chmod 755 "$APP"
chmod 600 "$APP/.env"

value() { grep -m1 "^$1=" "$APP/.env" | cut -d= -f2-; }
DBPASS="$(value POSTGRES_PASSWORD)"
ADMIN_PATH="$(value ADMIN_URL)"

systemctl enable --now postgresql
cd /tmp
if ! sudo -u postgres psql -tAc "SELECT 1 FROM pg_roles WHERE rolname='jahizsara'" | grep -q 1; then
  echo "CREATE ROLE jahizsara LOGIN PASSWORD '$DBPASS';" | sudo -u postgres psql -v ON_ERROR_STOP=1
fi
sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='jahizsara'" | grep -q 1 || sudo -u postgres createdb -O jahizsara jahizsara

cd "$APP"
manage() { sudo -u jahizsara "$APP/venv/bin/python" manage.py "$@"; }
manage migrate --noinput
manage collectstatic --noinput

cp deploy/jahizsara.service /etc/systemd/system/jahizsara.service
systemctl daemon-reload
systemctl enable jahizsara
systemctl restart jahizsara

NAMES="$DOMAIN"
CERT_ARGS=(-d "$DOMAIN")
if getent hosts "www.$DOMAIN" >/dev/null; then NAMES="$DOMAIN www.$DOMAIN"; CERT_ARGS+=(-d "www.$DOMAIN"); fi
sed -e "s/server_name example.ir www.example.ir;/server_name $NAMES;/" -e "s#location /admin/ {#location /$ADMIN_PATH {#" \
  deploy/nginx.conf > /etc/nginx/sites-available/jahizsara
ln -sf /etc/nginx/sites-available/jahizsara /etc/nginx/sites-enabled/jahizsara
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl reload nginx

# فایروال؛ پورت فعلی SSH باز می‌ماند
SSH_PORTS="$(sshd -T 2>/dev/null | awk '$1=="port"{print $2}' || true)"
for port in ${SSH_PORTS:-22}; do ufw allow "$port/tcp"; done
ufw allow 'Nginx Full'
ufw --force enable

cat > /tmp/jahizsara.cron <<EOF
0 3 1 * * cd $APP && venv/bin/python manage.py backup_orders >> $BACKUPS/backup.log 2>&1
0 4 * * * cd $APP && venv/bin/python manage.py full_backup >> $BACKUPS/backup.log 2>&1
EOF
crontab -u jahizsara /tmp/jahizsara.cron

if ! certbot --nginx "${CERT_ARGS[@]}" --non-interactive --agree-tos -m "$EMAIL" --redirect --reinstall; then
  echo "هشدار: گواهی SSL گرفته نشد. DNS دامنه را بررسی کنید و دوباره همین دستور را اجرا کنید."
fi

read -rp "شماره موبایل مدیر (برای رد شدن Enter): " PHONE
if [[ -n $PHONE ]]; then
  read -rsp "رمز مدیر (حداقل ۱۲ کاراکتر): " PASSWORD; echo
  manage create_admin --phone "$PHONE" --password "$PASSWORD"
fi

echo
echo "سایت:  https://$DOMAIN"
echo "پنل:   https://$DOMAIN/$ADMIN_PATH"
echo "مهم: یک نسخه از $APP/.env را جای امنی بیرون از سرور نگه دارید."

@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul || (echo Python is not installed or not on PATH.& pause& exit /b 1)
if not exist .env (
  echo Creating a local development .env file...
  python -c "import secrets; from cryptography.fernet import Fernet; from pathlib import Path; Path('.env').write_text('DJANGO_DEBUG=1\nDJANGO_SECRET_KEY='+secrets.token_urlsafe(64)+'\nFIELD_ENCRYPTION_KEY='+Fernet.generate_key().decode()+'\nDJANGO_ALLOWED_HOSTS=localhost,127.0.0.1\nSITE_URL=http://127.0.0.1:8000\nADMIN_2FA_REQUIRED=0\n', encoding='utf-8')"
  if errorlevel 1 (echo Could not generate keys. Run: pip install -r requirements.txt& pause& exit /b 1)
  echo .env created.
) else (
  echo .env already exists; it was not overwritten.
)
echo.
echo Next commands:
echo python manage.py check
echo python manage.py migrate
echo python manage.py create_admin --phone 09120000000 --password "Use-A-New-Strong-Password-123!"
echo python manage.py runserver
pause

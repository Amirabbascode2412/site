@echo off
setlocal
cd /d %~dp0
call venv\Scripts\activate
set PYTHONUTF8=1
python -m pip install -q -r requirements.txt pip-audit bandit
set REPORT=security_report.txt

echo ===== 1. tests ===== > %REPORT%
set DJANGO_DEBUG=1
set ADMIN_2FA_REQUIRED=0
python manage.py test core >> %REPORT% 2>&1

echo ===== 2. dependencies ===== >> %REPORT%
pip-audit -r requirements.txt >> %REPORT% 2>&1

echo ===== 3. static code scan ===== >> %REPORT%
bandit -r core jahizsara manage.py -x core/tests >> %REPORT% 2>&1

echo ===== 4. production settings ===== >> %REPORT%
set DJANGO_DEBUG=0
set ADMIN_2FA_REQUIRED=1
set DJANGO_SECRET_KEY=check-only-key-abcdefghijklmnopqrstuvwxyz-0123456789-XYZ
set FIELD_ENCRYPTION_KEY=Y2hlY2stb25seS1rZXktMzItYnl0ZXMtbG9uZy0wMDA=
set SITE_URL=https://example.ir
python manage.py check --deploy >> %REPORT% 2>&1

type %REPORT%
pause

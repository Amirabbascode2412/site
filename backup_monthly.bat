@echo off
cd /d %~dp0
call venv\Scripts\activate
set PYTHONUTF8=1
set DJANGO_DEBUG=1
python manage.py backup_orders >> backup_log.txt 2>&1
python manage.py full_backup >> backup_log.txt 2>&1

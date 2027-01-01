@echo off
cd /d %~dp0
if not exist venv python -m venv venv
call venv\Scripts\activate
python -m pip install -q -r requirements.txt
set DJANGO_DEBUG=1
python manage.py migrate
python manage.py runserver
pause

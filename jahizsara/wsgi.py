"""نقطه ورود WSGI برای Gunicorn."""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "jahizsara.settings")
application = get_wsgi_application()

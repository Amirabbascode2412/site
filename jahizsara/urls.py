"""مسیریابی اصلی پروژه."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from core.admin_help import help_page

urlpatterns = [
    path(settings.ADMIN_URL + "help/", admin.site.admin_view(help_page), name="admin_guide"),
    path(settings.ADMIN_URL, admin.site.urls),
    path("", include("core.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

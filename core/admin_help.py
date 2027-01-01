"""صفحه آموزش داخل پنل مدیریت."""
from django.conf import settings
from django.contrib import admin
from django.shortcuts import render


def help_page(request):
    return render(request, "admin/help.html", {
        **admin.site.each_context(request),
        "title": "آموزش پنل مدیریت",
        "admin_url": settings.ADMIN_URL,
        "sms_real": settings.SMS_BACKEND == "kavenegar",
        "sandbox": settings.ZIBAL_SANDBOX,
    })

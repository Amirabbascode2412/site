from django.apps import AppConfig, apps


class CoreConfig(AppConfig):
    name = "core"
    verbose_name = "فروشگاه"

    def ready(self):
        apps.get_app_config("axes").verbose_name = "امنیت ورود (AXES)"

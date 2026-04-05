from django.apps import AppConfig


class TiendaConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = 'tienda'

    def ready(self):
        # Importa los custom checks para que Django los registre en `manage.py check`.
        from . import checks  # noqa: F401
        from . import signals  # noqa: F401

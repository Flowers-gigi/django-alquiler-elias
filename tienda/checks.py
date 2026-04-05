from pathlib import Path

from django.conf import settings
from django.core.checks import Error, Warning, register


@register()
def tienda_project_checks(app_configs, **kwargs):
    issues = []

    session_timeout = getattr(settings, "SESSION_TIMEOUT_SECONDS", None)
    if session_timeout is None:
        issues.append(
            Error(
                "Falta la configuración SESSION_TIMEOUT_SECONDS.",
                hint="Define SESSION_TIMEOUT_SECONDS en settings.py para el AutoLogoutMiddleware.",
                id="tienda.E001",
            )
        )
    elif not isinstance(session_timeout, int) or session_timeout <= 0:
        issues.append(
            Error(
                "SESSION_TIMEOUT_SECONDS debe ser un entero positivo.",
                hint="Usa un valor como 1800 para 30 minutos.",
                id="tienda.E002",
            )
        )

    secret_key = getattr(settings, "SECRET_KEY", "")
    if "django-insecure-dev-key-change-me" in secret_key:
        issues.append(
            Warning(
                "Se está usando la SECRET_KEY de desarrollo por defecto.",
                hint="Configura DJANGO_SECRET_KEY en variables de entorno antes de desplegar.",
                id="tienda.W001",
            )
        )

    template_dirs = getattr(settings, "TEMPLATES", [])
    if template_dirs:
        configured_dirs = template_dirs[0].get("DIRS", [])
        for template_dir in configured_dirs:
            if not Path(template_dir).exists():
                issues.append(
                    Warning(
                        f"La carpeta de plantillas configurada no existe: {template_dir}",
                        hint="Crea la carpeta o corrige la ruta en TEMPLATES['DIRS'].",
                        id="tienda.W002",
                    )
                )

    return issues

from django.contrib.auth import logout
from django.contrib.sessions.models import Session
from django.utils import timezone
from django.conf import settings
from django.urls import reverse

from .models import PerfilUsuario


class AutoLogoutMiddleware:
    """
    Middleware para cerrar sesión automáticamente por inactividad.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            perfil, _ = PerfilUsuario.objects.get_or_create(usuario=request.user)
            allowed_paths = {
                reverse("tienda:logout"),
                reverse("tienda:password_change_initial"),
            }
            if perfil.debe_cambiar_password and request.path not in allowed_paths:
                from django.shortcuts import redirect
                return redirect("tienda:password_change_initial")

            # Obtener la última actividad de la sesión
            last_activity = request.session.get('last_activity')
            if last_activity:
                # Convertir a datetime
                last_activity_time = timezone.datetime.fromisoformat(last_activity)
                # Calcular tiempo transcurrido
                elapsed = (timezone.now() - last_activity_time).total_seconds()
                # Timeout: 30 minutos (configurable)
                timeout = getattr(settings, 'SESSION_TIMEOUT_SECONDS', 1800)  # 30 min default
                if elapsed > timeout:
                    logout(request)
                    # Opcional: redirigir a login
                    from django.shortcuts import redirect
                    return redirect('tienda:login')  # Asumiendo que hay una URL 'login'

            # Actualizar última actividad
            request.session['last_activity'] = timezone.now().isoformat()

        response = self.get_response(request)
        return response

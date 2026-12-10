from functools import wraps

from django.core.exceptions import PermissionDenied

from .models import Usuario


def _perfil_required(perfil):
    def decorator(view):
        @wraps(view)
        def envolvida(request, *args, **kwargs):
            if getattr(request.user, "perfil", None) != perfil:
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return envolvida

    return decorator


coordenador_required = _perfil_required(Usuario.Perfil.COORDENADOR)
formador_required = _perfil_required(Usuario.Perfil.FORMADOR)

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


def coordenador_para_gravar(view):
    """Consulta (GET) liberada para qualquer perfil logado; gravação (POST etc.) só do coordenador.

    O login já é exigido pelo LoginRequiredMiddleware. Esconder o formulário na tela não basta:
    a trava de verdade é esta.
    """

    @wraps(view)
    def envolvida(request, *args, **kwargs):
        if request.method not in ("GET", "HEAD") and getattr(request.user, "perfil", None) != Usuario.Perfil.COORDENADOR:
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return envolvida

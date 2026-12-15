import ipaddress

from django.conf import settings
from django.contrib.auth.backends import ModelBackend
from django.core.exceptions import PermissionDenied

from . import services


def ip_do_cliente(request):
    """IP de quem fez a requisição, ou None.

    Na Vercel o app fica atrás do proxy dela, que reescreve o X-Forwarded-For com o IP real
    (o cliente não consegue forjar). Fora dela, o cabeçalho é ignorado: vale o REMOTE_ADDR.
    """
    if request is None:
        return None
    valor = request.META.get("REMOTE_ADDR", "")
    if getattr(settings, "NA_VERCEL", False) and request.META.get("HTTP_X_FORWARDED_FOR"):
        valor = request.META["HTTP_X_FORWARDED_FOR"].split(",")[0]
    try:
        return str(ipaddress.ip_address(valor.strip()))
    except ValueError:
        return None


class BackendComLimite(ModelBackend):
    """O ModelBackend com limite de tentativas. Vale para a tela de login e para o /admin/."""

    def authenticate(self, request, username=None, password=None, ip=None, **kwargs):
        if username is None or password is None:
            return None
        ip = ip or ip_do_cliente(request)
        if services.login_bloqueado(username, ip):
            # PermissionDenied faz o Django parar aqui, sem tentar a senha.
            raise PermissionDenied
        usuario = super().authenticate(request, username=username, password=password, **kwargs)
        services.registrar_resultado_do_login(username, ip, entrou=usuario is not None)
        return usuario

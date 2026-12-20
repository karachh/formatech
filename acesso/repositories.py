from django.contrib.auth import authenticate

from core.repositories import excluir, salvar

from .models import TentativaLogin, Usuario


class LoginEmUso(Exception):
    """O banco recusou o usuário pela UNIQUE do username (nome gerado pelo Django)."""


def autenticar_usuario(username, senha, ip=None):
    """Devolve o Usuario se as credenciais forem válidas; senão, None."""
    return authenticate(username=username, password=senha, ip=ip)


def contar_falhas_de_login(desde, username=None, ip=None):
    """Falhas desde a hora dada, filtradas pelo login, pelo IP ou pelos dois."""
    filtro = {campo: valor for campo, valor in (("username", username), ("ip", ip)) if valor is not None}
    return TentativaLogin.objects.filter(criado_em__gte=desde, **filtro).count()


def registrar_falha_de_login(username, ip):
    TentativaLogin.objects.create(username=username, ip=ip)


def apagar_falhas_de_login(username=None, antes_de=None):
    """Apaga as falhas de um login (depois de entrar) ou as anteriores a uma hora (limpeza)."""
    consulta = TentativaLogin.objects.all()
    if username is not None:
        consulta = consulta.filter(username=username)
    if antes_de is not None:
        consulta = consulta.filter(criado_em__lt=antes_de)
    consulta.delete()


def listar_usuarios_formadores():
    return list(Usuario.objects.filter(perfil=Usuario.Perfil.FORMADOR).order_by("username"))


def listar_usuarios():
    # formador_set: o cadastro de formador ligado a cada login, para a lista mostrar.
    return list(Usuario.objects.prefetch_related("formador_set").order_by("perfil", "username"))


def buscar_usuario(usuario_id):
    """Levanta Usuario.DoesNotExist se o id não existir."""
    return Usuario.objects.get(pk=usuario_id)


def salvar_usuario(usuario):
    return salvar(usuario, "acesso_usuario_username_key", LoginEmUso)


def excluir_usuario(usuario):
    # O formador ligado a este login fica sem login (SET_NULL), não é apagado.
    excluir(usuario)

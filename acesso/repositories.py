from django.contrib.auth import authenticate

from core.repositories import excluir, salvar

from .models import Usuario


class LoginEmUso(Exception):
    """O banco recusou o usuário pela UNIQUE do username (nome gerado pelo Django)."""


def autenticar_usuario(username, senha):
    """Devolve o Usuario se as credenciais forem válidas; senão, None."""
    return authenticate(username=username, password=senha)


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

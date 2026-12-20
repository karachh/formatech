from datetime import timedelta

from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError
from django.utils import timezone

from . import repositories
from .models import Usuario

MENSAGEM_LOGIN_EM_USO = "Já existe um usuário com esse login."
MENSAGEM_SENHAS_DIFERENTES = "As duas senhas não conferem."
MENSAGEM_BLOQUEIO = "Muitas tentativas erradas. Espere 15 minutos e tente de novo."

# Limite de tentativas, contando só as falhas da janela:
# - por login e IP: quem tenta adivinhar uma senha é barrado sem travar o dono da conta, que entra de outro lugar;
# - por IP: quem tenta uma senha em vários logins;
# - por login, somando todos os IPs: teto para o ataque distribuído.
JANELA_LOGIN = timedelta(minutes=15)
FALHAS_POR_LOGIN = 5
FALHAS_POR_IP = 20
FALHAS_POR_LOGIN_DE_TODOS_OS_IPS = 50


def autenticar(username, senha, ip=None):
    # A mesma mensagem com ou sem o login existir: não revela quem tem conta.
    if login_bloqueado(username, ip):
        raise ValidationError(MENSAGEM_BLOQUEIO)
    usuario = repositories.autenticar_usuario(username, senha, ip)
    if usuario is None:
        raise ValidationError("Usuário ou senha inválidos.")
    return usuario


def login_bloqueado(username, ip):
    desde = timezone.now() - JANELA_LOGIN
    if ip is None:  # sem saber de onde vem, vale o limite curto por login
        return repositories.contar_falhas_de_login(desde, username=username) >= FALHAS_POR_LOGIN
    return (
        repositories.contar_falhas_de_login(desde, username=username, ip=ip) >= FALHAS_POR_LOGIN
        or repositories.contar_falhas_de_login(desde, ip=ip) >= FALHAS_POR_IP
        or repositories.contar_falhas_de_login(desde, username=username) >= FALHAS_POR_LOGIN_DE_TODOS_OS_IPS
    )


def registrar_resultado_do_login(username, ip, entrou):
    """Falha conta para o bloqueio; acerto zera as falhas daquele login."""
    if entrou:
        repositories.apagar_falhas_de_login(username=username)
        return
    repositories.registrar_falha_de_login(username, ip)
    # Limpeza: o que saiu da janela não conta mais.
    repositories.apagar_falhas_de_login(antes_de=timezone.now() - JANELA_LOGIN)


def listar_usuarios_formadores():
    """Logins que podem ser vinculados a um formador."""
    return repositories.listar_usuarios_formadores()


def listar_usuarios():
    return repositories.listar_usuarios()


def buscar_usuario(usuario_id):
    return repositories.buscar_usuario(usuario_id)


def criar_usuario(username, perfil, senha, confirmacao, nome=""):
    usuario = Usuario(username=(username or "").strip(), perfil=perfil, nome=(nome or "").strip())
    _definir_senha(usuario, senha, confirmacao)
    return _validar_e_salvar(usuario)


def editar_usuario(usuario_id, perfil, ativo, quem_edita_id, nome=""):
    usuario = repositories.buscar_usuario(usuario_id)
    # Sem estas travas, o coordenador pode se trancar fora e deixar o sistema sem coordenador.
    if usuario.pk == quem_edita_id:
        if perfil != Usuario.Perfil.COORDENADOR:
            raise ValidationError({"perfil": "Você não pode tirar o próprio perfil de coordenador."})
        if not ativo:
            raise ValidationError({"ativo": "Você não pode desativar o próprio login."})
    usuario.perfil, usuario.is_active, usuario.nome = perfil, ativo, (nome or "").strip()
    return _validar_e_salvar(usuario)


def excluir_usuario(usuario_id, quem_exclui_id):
    """Apaga um login criado por engano. O formador ligado a ele continua, só sem login."""
    usuario = repositories.buscar_usuario(usuario_id)
    if usuario.pk == quem_exclui_id:
        raise ValidationError("Você não pode excluir o próprio login.")
    repositories.excluir_usuario(usuario)
    return usuario


def redefinir_senha(usuario_id, senha, confirmacao):
    usuario = repositories.buscar_usuario(usuario_id)
    _definir_senha(usuario, senha, confirmacao)
    return repositories.salvar_usuario(usuario)


def _definir_senha(usuario, senha, confirmacao):
    if senha != confirmacao:
        raise ValidationError({"confirmacao": MENSAGEM_SENHAS_DIFERENTES})
    # Roda as regras de AUTH_PASSWORD_VALIDATORS (config/settings.py).
    password_validation.validate_password(senha, usuario)
    usuario.set_password(senha)


def _validar_e_salvar(usuario):
    # clean_fields não checa a UNIQUE do login (isso consultaria o banco): quem garante é o banco.
    usuario.clean_fields()
    try:
        return repositories.salvar_usuario(usuario)
    except repositories.LoginEmUso:
        raise ValidationError({"username": MENSAGEM_LOGIN_EM_USO})

from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError

from . import repositories
from .models import Usuario

MENSAGEM_LOGIN_EM_USO = "Já existe um usuário com esse login."
MENSAGEM_SENHAS_DIFERENTES = "As duas senhas não conferem."


def autenticar(username, senha):
    usuario = repositories.autenticar_usuario(username, senha)
    if usuario is None:
        raise ValidationError("Usuário ou senha inválidos.")
    return usuario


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
    # Roda o que estiver em AUTH_PASSWORD_VALIDATORS (hoje, nada).
    password_validation.validate_password(senha, usuario)
    usuario.set_password(senha)


def _validar_e_salvar(usuario):
    # clean_fields não checa a UNIQUE do login (isso consultaria o banco): quem garante é o banco.
    usuario.clean_fields()
    try:
        return repositories.salvar_usuario(usuario)
    except repositories.LoginEmUso:
        raise ValidationError({"username": MENSAGEM_LOGIN_EM_USO})

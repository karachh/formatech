from django.contrib import messages
from django.contrib.auth import login as login_django
from django.contrib.auth import logout as logout_django
from django.contrib.auth.decorators import login_not_required
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.ordenacao import ordenar
from relatorios import services as relatorios

from . import services
from .backends import ip_do_cliente
from .decorators import coordenador_required
from .forms import EditarUsuarioForm, LoginForm, SenhaForm, UsuarioForm
from .models import Usuario


@login_not_required
def login(request):
    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            usuario = services.autenticar(**form.cleaned_data, ip=ip_do_cliente(request))
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            login_django(request, usuario)
            return redirect("acesso:home")
    return render(request, "acesso/login.html", {"form": form})


@require_POST
def logout(request):
    logout_django(request)
    return redirect("acesso:login")


def home(request):
    hoje = timezone.localdate()
    if request.user.perfil == request.user.Perfil.COORDENADOR:
        painel = relatorios.painel_do_coordenador(hoje)
    else:
        painel = relatorios.painel_do_formador(request.user.pk, hoje)
    agenda = relatorios.agenda_do_inicio(hoje, request.GET.get("mes"))
    return render(request, "acesso/home.html", {"painel": painel, "hoje": hoje, "agenda": agenda})


@coordenador_required
def usuarios(request):
    form = UsuarioForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            usuario = services.criar_usuario(**form.cleaned_data)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, f"Usuário “{usuario}” criado.")
            return redirect("acesso:usuarios")
    lista, ordem = ordenar(services.listar_usuarios(), request.GET.get("ordem"), COLUNAS_USUARIOS)
    return render(request, "acesso/usuarios.html", {"form": form, "usuarios": lista, "ordem_aplicada": ordem})


COLUNAS_USUARIOS = {
    "nome": lambda usuario: usuario.nome,
    "login": lambda usuario: usuario.username,
    "perfil": lambda usuario: usuario.get_perfil_display(),
    "situacao": lambda usuario: usuario.is_active,
    "formador": lambda usuario: next((formador.nome for formador in usuario.formador_set.all()), None),
}


def _buscar_usuario(usuario_id):
    try:
        return services.buscar_usuario(usuario_id)
    except Usuario.DoesNotExist:
        raise Http404("Usuário não encontrado.")


def _tela_de_edicao(request, usuario, form, senha_form):
    return render(
        request,
        "acesso/editar_usuario.html",
        {"usuario": usuario, "form": form, "senha_form": senha_form},
    )


@coordenador_required
def editar_usuario(request, usuario_id):
    usuario = _buscar_usuario(usuario_id)
    form = EditarUsuarioForm(
        request.POST or None, initial={"nome": usuario.nome, "perfil": usuario.perfil, "ativo": usuario.is_active}
    )
    if request.method == "POST" and form.is_valid():
        try:
            usuario = services.editar_usuario(usuario_id, quem_edita_id=request.user.pk, **form.cleaned_data)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, f"Usuário “{usuario}” alterado.")
            return redirect("acesso:usuarios")
    return _tela_de_edicao(request, usuario, form, SenhaForm())


@coordenador_required
@require_POST
def redefinir_senha(request, usuario_id):
    usuario = _buscar_usuario(usuario_id)
    senha_form = SenhaForm(request.POST)
    if senha_form.is_valid():
        try:
            services.redefinir_senha(usuario_id, **senha_form.cleaned_data)
        except ValidationError as erro:
            senha_form.add_error(None, erro)
        else:
            messages.success(request, f"Senha de “{usuario}” redefinida.")
            return redirect("acesso:usuarios")
    form = EditarUsuarioForm(initial={"nome": usuario.nome, "perfil": usuario.perfil, "ativo": usuario.is_active})
    return _tela_de_edicao(request, usuario, form, senha_form)


@coordenador_required
@require_POST
def excluir_usuario(request, usuario_id):
    try:
        usuario = services.excluir_usuario(usuario_id, quem_exclui_id=request.user.pk)
    except Usuario.DoesNotExist:
        raise Http404("Usuário não encontrado.")
    except ValidationError as erro:
        messages.error(request, erro.message)
    else:
        messages.success(request, f"Usuário “{usuario}” excluído.")
    return redirect("acesso:usuarios")

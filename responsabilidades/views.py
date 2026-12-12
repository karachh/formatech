"""Tela de distribuição do coordenador: perseverantes por formador e frentes por formador.

As views só leem o pedido, chamam o serviço e devolvem o template. Quem decide é o serviço
(responsabilidades.services): turma encerrada, formador inativo e outras recusas voltam como
ValidationError e viram mensagem aqui.
"""
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme, urlencode
from django.views.decorators.http import require_POST

from acesso.decorators import coordenador_required
from cadastros import services as cadastros
from core import desfazer

from . import services
from .forms import FrenteForm, TurmaFiltroForm
from .models import Frente

ABAS = (("perseverantes", "Perseverantes"), ("frentes", "Frentes"))
SEM_RESPONSAVEL = "nenhum"


# ---------- Apoio ----------


def _url(ciclo_id, aba="perseverantes", **extra):
    consulta = {"ciclo": ciclo_id, "aba": aba, **extra}
    return f"{reverse('responsabilidades:distribuicao')}?{urlencode({k: v for k, v in consulta.items() if v})}"


def _proximo(request, padrao):
    """O `next` do formulário, se for deste site; senão, a tela padrão."""
    destino = request.POST.get("next")
    if destino and url_has_allowed_host_and_scheme(
        destino, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return destino
    return padrao


def _ids(valores):
    """Ids numéricos, na ordem e sem repetir; o que não for número é ignorado."""
    return list(dict.fromkeys(int(v) for v in valores if str(v).isdigit()))


def _link_do_aviso(aviso, ciclo_id):
    """Para onde o link "Resolver" de cada tipo de aviso (RN010) leva."""
    alvo = aviso.alvo
    if aviso.tipo == "perseverante_sem_responsavel":
        return _url(ciclo_id) + f"#perseverante-{alvo.pk}"
    if aviso.tipo == "formador_inativo_com_perseverantes":
        return _url(ciclo_id) + f"#coluna-{alvo.pk}"
    if aviso.tipo == "formador_sem_frente":
        return _url(ciclo_id, "frentes") + f"#formador-{alvo.pk}"
    return _url(ciclo_id, "frentes") + f"#frente-{alvo.pk}"


def _distribuicao_da_consulta(request):
    """Filtro e dados da turma de ?ciclo=; sem ele (ou inválido), a turma de hoje, como no cronograma."""
    hoje = timezone.localdate()
    pedido = request.GET.copy()
    if not pedido.get("ciclo"):
        atual = cadastros.buscar_ciclo_da_data(hoje)
        pedido["ciclo"] = atual.pk if atual else ""
    filtro = TurmaFiltroForm(pedido, ciclos=cadastros.listar_ciclos())
    filtro.fields["ciclo"].widget.attrs["data-atalho"] = "busca"
    ciclo_id = filtro.cleaned_data["ciclo"] if filtro.is_valid() else None
    return filtro, services.distribuicao_do_ciclo(ciclo_id or None, hoje)


def _renderizar(request, form_frente=None, aba=None):
    filtro, dados = _distribuicao_da_consulta(request)
    aba = aba or request.GET.get("aba")
    aba = aba if aba in dict(ABAS) else "perseverantes"
    editar = request.GET.get("editar", "")
    contexto = {"filtro": filtro, "dados": dados, "aba": aba, "form_frente": form_frente or FrenteForm()}
    if dados is not None:
        ciclo_id = dados["ciclo"].pk
        ativos = [linha["formador"] for linha in dados["formadores"] if linha["formador"].ativo]
        por_frente = {item["frente"].pk: len(item["formadores"]) for item in dados["frentes"]}
        marcadas = services.frentes_por_formador(ciclo_id)
        contexto.update(
            abas=[{"rotulo": r, "url": _url(ciclo_id, a), "atual": a == aba} for a, r in ABAS],
            avisos=[{"texto": a.texto, "url": _link_do_aviso(a, ciclo_id)} for a in dados["avisos"]],
            formadores_ativos=ativos,
            total_perseverantes=len(dados["sem_responsavel"]) + sum(l["carga"] for l in dados["formadores"]),
            linhas_frentes=[
                {
                    "formador": formador,
                    "celulas": [
                        {"frente": item["frente"], "marcada": item["frente"] in marcadas.get(formador.pk, [])}
                        for item in dados["frentes"]
                    ],
                }
                for formador in ativos
            ],
            lista_frentes=[
                {"frente": f, "formadores": por_frente.get(f.pk) if f.ativa else None}
                for f in services.listar_frentes(incluir_inativas=True)
            ],
            editar_id=int(editar) if editar.isdigit() else None,
            ciclo_id=ciclo_id,
        )
    return render(request, "responsabilidades/distribuicao.html", contexto)


def _mudar_situacao(request, frente_id, servico, feito):
    try:
        frente = servico(frente_id)
    except Frente.DoesNotExist:
        raise Http404("Frente não encontrada.")
    except ValidationError as erro:
        messages.error(request, " ".join(erro.messages))
    else:
        messages.success(request, feito.format(frente.nome))
    return redirect(_proximo(request, _url(request.POST.get("ciclo"), "frentes")))


def _mudar_responsavel(request, ids, destino):
    """Grava num serviço só (NFR001) e avisa com o resumo e o "Desfazer"."""
    ids = _ids(ids)
    if not ids:
        messages.warning(request, "Nenhum perseverante selecionado.")
        return
    hoje = timezone.localdate()
    try:
        if destino == SEM_RESPONSAVEL:
            resultado = services.remover_responsavel(ids, hoje)
            complemento = "sem responsável"
        else:
            resultado = services.atribuir_perseverantes(destino, ids, hoje)
            complemento = f"com {cadastros.buscar_formador(destino).nome}"
    except ValidationError as erro:
        messages.error(request, " ".join(erro.messages))
        return
    n = len(resultado.atribuidos)
    if not n:
        messages.warning(request, "Nada mudou: os perseverantes escolhidos já estavam assim.")
        return
    texto = f"{n} perseverante{'s' if n != 1 else ''} agora {complemento}."
    desfazer.oferecer(
        request, texto, reverse("responsabilidades:desfazer"), {"anteriores": resultado.anteriores}
    )


# ---------- Tela ----------


@coordenador_required
def distribuicao(request):
    return _renderizar(request)


# ---------- Perseverantes ----------


@coordenador_required
@require_POST
def mover(request):
    """O "Mover" do cartão (select) ou o arrastar (campos `ids` e `destino`)."""
    cartao = request.POST.get("mover")
    if cartao:
        ids, destino = [cartao], request.POST.get(f"formador_{cartao}")
    else:
        ids, destino = request.POST.getlist("ids"), request.POST.get("destino")
    if not destino:
        messages.warning(request, "Escolha o responsável.")
    else:
        _mudar_responsavel(request, ids, destino)
    return redirect(_proximo(request, reverse("responsabilidades:distribuicao")))


@coordenador_required
@require_POST
def lote(request):
    """A barra de lote: "Atribuir a [formador]" ou "Remover responsável" para os marcados."""
    if request.POST.get("acao") == "remover":
        _mudar_responsavel(request, request.POST.getlist("ids"), SEM_RESPONSAVEL)
    elif not request.POST.get("formador_lote"):
        messages.warning(request, "Escolha o formador na barra.")
    else:
        _mudar_responsavel(request, request.POST.getlist("ids"), request.POST.get("formador_lote"))
    return redirect(_proximo(request, reverse("responsabilidades:distribuicao")))


@coordenador_required
@require_POST
def desfazer_distribuicao(request):
    dados = desfazer.consumir(request, request.POST.get("token"))
    if dados is None:
        messages.warning(request, "Não dá mais para desfazer.")
    else:
        try:
            services.restaurar_responsaveis(dados["anteriores"], timezone.localdate())
        except ValidationError as erro:
            messages.error(request, " ".join(erro.messages))
        else:
            messages.success(request, "Desfeito.")
    return redirect(_proximo(request, reverse("responsabilidades:distribuicao")))


# ---------- Frentes ----------


@coordenador_required
@require_POST
def salvar_frentes(request, formador_id):
    """Grava a linha do formador: o conjunto marcado substitui o anterior."""
    ciclo_id = request.POST.get("ciclo")
    try:
        frentes = services.definir_frentes_do_formador(formador_id, ciclo_id, _ids(request.POST.getlist("frente_ids")))
        nome = cadastros.buscar_formador(formador_id).nome
    except ValidationError as erro:
        messages.error(request, " ".join(erro.messages))
    else:
        messages.success(request, f"Frentes de {nome} salvas ({len(frentes)}).")
    return redirect(_proximo(request, _url(ciclo_id, "frentes")))


@coordenador_required
def cadastrar_frente(request):
    form = FrenteForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            frente = services.cadastrar_frente(**form.cleaned_data)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, f"Frente “{frente.nome}” cadastrada.")
            return redirect(_proximo(request, _url(request.POST.get("ciclo"), "frentes")))
    if request.method == "POST":
        return _renderizar(request, form_frente=form, aba="frentes")  # reabre o diálogo com os erros
    return redirect(_url(request.GET.get("ciclo"), "frentes"))


@coordenador_required
@require_POST
def editar_frente(request, frente_id):
    volta = _proximo(request, _url(request.POST.get("ciclo"), "frentes"))
    form = FrenteForm(request.POST)
    if not form.is_valid():
        messages.error(request, "O nome da frente não pode ficar em branco.")
        return redirect(volta)
    try:
        frente = services.editar_frente(frente_id, **form.cleaned_data)
    except Frente.DoesNotExist:
        raise Http404("Frente não encontrada.")
    except ValidationError as erro:
        messages.error(request, " ".join(erro.messages))
    else:
        messages.success(request, f"Frente “{frente.nome}” alterada.")
    return redirect(volta)


@coordenador_required
@require_POST
def inativar_frente(request, frente_id):
    return _mudar_situacao(request, frente_id, services.inativar_frente, "Frente “{}” inativada.")


@coordenador_required
@require_POST
def reativar_frente(request, frente_id):
    return _mudar_situacao(request, frente_id, services.reativar_frente, "Frente “{}” reativada.")

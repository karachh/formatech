"""Tela de responsabilidades do coordenador: perseverantes, frentes e ministérios de cada formador.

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
from core import autosalvar, desfazer

from . import services
from .forms import FrenteForm, MinisterioForm, TurmaFiltroForm
from .models import Frente, Ministerio

ABAS = (("perseverantes", "Perseverantes"), ("frentes", "Frentes"), ("ministerios", "Ministérios"))
SEM_RESPONSAVEL = "nenhum"


# ---------- Apoio ----------


def _url(ciclo_id, aba="perseverantes", **extra):
    consulta = {"ciclo": ciclo_id, "aba": aba, **extra}
    return f"{reverse('responsabilidades:responsabilidades')}?{urlencode({k: v for k, v in consulta.items() if v})}"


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


def _nomes(perseverantes, limite=3):
    """"Ana", "Ana e Bia", "Ana, Bia e Caio" ou "Ana, Bia, Caio e mais 2"."""
    nomes = [p.nome for p in perseverantes]
    if len(nomes) > limite:
        return f"{', '.join(nomes[:limite])} e mais {len(nomes) - limite}"
    return " e ".join([", ".join(nomes[:-1]), nomes[-1]]) if len(nomes) > 1 else nomes[0]


def _dados_da_consulta(request):
    """Filtro e dados da turma de ?ciclo=; sem ele, a turma de hoje (ou a próxima), como no cronograma."""
    hoje = timezone.localdate()
    pedido = request.GET.copy()
    if not pedido.get("ciclo"):
        atual = cadastros.buscar_ciclo_padrao(hoje)
        pedido["ciclo"] = atual.pk if atual else ""
    filtro = TurmaFiltroForm(pedido, ciclos=cadastros.listar_ciclos())
    filtro.fields["ciclo"].widget.attrs["data-atalho"] = "busca"
    ciclo_id = filtro.cleaned_data["ciclo"] if filtro.is_valid() else None
    return filtro, services.responsabilidades_do_ciclo(ciclo_id or None, hoje)


def _grade(dados, lista, chave):
    """A grade formador x frente (ou ministério) no mesmo formato para as duas abas.

    Coluna sem ninguém marcado vem com `total` 0: é a frente ou o ministério sem responsável (RN010: só aviso).
    """
    colunas = [{"item": coluna[chave], "total": len(coluna["formadores"])} for coluna in dados[lista]]
    return {
        "colunas": colunas,
        "linhas": [
            {
                "formador": linha["formador"],
                "celulas": [
                    {"item": coluna["item"], "marcada": coluna["item"] in linha[lista], "vazia": not coluna["total"]}
                    for coluna in colunas
                ],
            }
            for linha in dados["formadores"]
            if linha["formador"].ativo
        ],
        "sem_responsavel": [coluna["item"].nome for coluna in colunas if not coluna["total"]],
    }


def _renderizar(request, form_frente=None, form_ministerio=None, aba=None):
    filtro, dados = _dados_da_consulta(request)
    aba = aba or request.GET.get("aba")
    aba = aba if aba in dict(ABAS) else "perseverantes"
    editar = request.GET.get("editar", "")
    contexto = {
        "filtro": filtro,
        "dados": dados,
        "aba": aba,
        "form_frente": form_frente or FrenteForm(),
        "form_ministerio": form_ministerio or MinisterioForm(),
    }
    if dados is not None:
        ciclo_id = dados["ciclo"].pk
        ativos = [linha["formador"] for linha in dados["formadores"] if linha["formador"].ativo]
        por_frente = {item["frente"].pk: len(item["formadores"]) for item in dados["frentes"]}
        por_ministerio = {item["ministerio"].pk: len(item["formadores"]) for item in dados["ministerios"]}
        contexto.update(
            abas=[{"rotulo": r, "url": _url(ciclo_id, a), "atual": a == aba} for a, r in ABAS],
            formadores_ativos=ativos,
            total_perseverantes=len(dados["sem_responsavel"]) + sum(l["carga"] for l in dados["formadores"]),
            grade_frentes=_grade(dados, "frentes", "frente"),
            lista_frentes=[
                {"frente": f, "formadores": por_frente.get(f.pk) if f.ativa else None}
                for f in services.listar_frentes(incluir_inativas=True)
            ],
            grade_ministerios=_grade(dados, "ministerios", "ministerio"),
            lista_ministerios=[
                {"ministerio": m, "formadores": por_ministerio.get(m.pk) if m.ativo else None}
                for m in services.listar_ministerios(incluir_inativos=True)
            ],
            editar_id=int(editar) if editar.isdigit() else None,
            ciclo_id=ciclo_id,
        )
    return render(request, "responsabilidades/responsabilidades.html", contexto)


def _mudar_situacao(request, registro_id, servico, feito, aba="frentes"):
    """Inativar, reativar ou excluir uma frente ou um ministério e voltar para a aba dele."""
    try:
        registro = servico(registro_id)
    except Frente.DoesNotExist:
        raise Http404("Frente não encontrada.")
    except Ministerio.DoesNotExist:
        raise Http404("Ministério não encontrado.")
    except ValidationError as erro:
        messages.error(request, " ".join(erro.messages))
    else:
        messages.success(request, feito.format(registro.nome))
    return redirect(_proximo(request, _url(request.POST.get("ciclo"), aba)))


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
    if not resultado.atribuidos:
        messages.warning(request, "Nada mudou: os perseverantes escolhidos já estavam assim.")
        return
    texto = f"{_nomes(resultado.atribuidos)} agora {complemento}."
    desfazer.oferecer(
        request, texto, reverse("responsabilidades:desfazer"), {"anteriores": resultado.anteriores}
    )


# ---------- Tela ----------


@coordenador_required
def responsabilidades(request):
    return _renderizar(request)


def endereco_antigo(request):
    """Endereço antigo: a Distribuição virou Responsabilidades (o decorator de lá barra o formador)."""
    consulta = request.GET.urlencode()
    return redirect(f"{reverse('responsabilidades:responsabilidades')}{'?' + consulta if consulta else ''}")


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
    return redirect(_proximo(request, reverse("responsabilidades:responsabilidades")))


@coordenador_required
@require_POST
def lote(request):
    """A barra de lote: "Atribuir a [formador]" ou "Remover responsável" para os marcados."""
    if request.POST.get("acao") == "remover":
        _mudar_responsavel(request, request.POST.getlist("ids"), SEM_RESPONSAVEL)
    elif not request.POST.get("formador_lote"):
        messages.warning(request, "Para atribuir, escolha o formador em “Atribuir a”.")
    else:
        _mudar_responsavel(request, request.POST.getlist("ids"), request.POST.get("formador_lote"))
    return redirect(_proximo(request, reverse("responsabilidades:responsabilidades")))


@coordenador_required
@require_POST
def desfazer_responsaveis(request):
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
    return redirect(_proximo(request, reverse("responsabilidades:responsabilidades")))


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
        if autosalvar.pedido_automatico(request):
            return autosalvar.resposta(" ".join(erro.messages))
        messages.error(request, " ".join(erro.messages))
    else:
        # Caixa marcada com JS: salva sozinha e só confirma, sem recarregar a página.
        if autosalvar.pedido_automatico(request):
            return autosalvar.resposta()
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


@coordenador_required
@require_POST
def excluir_frente(request, frente_id):
    return _mudar_situacao(request, frente_id, services.excluir_frente, "Frente “{}” excluída.")


# ---------- Ministérios ----------


@coordenador_required
@require_POST
def salvar_ministerios(request, formador_id):
    """Grava a linha do formador: o conjunto marcado (0 ou mais) substitui o anterior."""
    ciclo_id = request.POST.get("ciclo")
    try:
        ministerios = services.definir_ministerios_do_formador(
            formador_id, ciclo_id, _ids(request.POST.getlist("ministerio_ids"))
        )
        nome = cadastros.buscar_formador(formador_id).nome
    except ValidationError as erro:
        if autosalvar.pedido_automatico(request):
            return autosalvar.resposta(" ".join(erro.messages))
        messages.error(request, " ".join(erro.messages))
    else:
        if autosalvar.pedido_automatico(request):
            return autosalvar.resposta()
        messages.success(request, f"Ministérios de {nome} salvos ({len(ministerios)}).")
    return redirect(_proximo(request, _url(ciclo_id, "ministerios")))


@coordenador_required
def cadastrar_ministerio(request):
    form = MinisterioForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            ministerio = services.cadastrar_ministerio(**form.cleaned_data)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, f"Ministério “{ministerio.nome}” cadastrado.")
            return redirect(_proximo(request, _url(request.POST.get("ciclo"), "ministerios")))
    if request.method == "POST":
        return _renderizar(request, form_ministerio=form, aba="ministerios")  # reabre o diálogo com os erros
    return redirect(_url(request.GET.get("ciclo"), "ministerios"))


@coordenador_required
@require_POST
def editar_ministerio(request, ministerio_id):
    volta = _proximo(request, _url(request.POST.get("ciclo"), "ministerios"))
    form = MinisterioForm(request.POST)
    if not form.is_valid():
        messages.error(request, "O nome do ministério não pode ficar em branco.")
        return redirect(volta)
    try:
        ministerio = services.editar_ministerio(ministerio_id, **form.cleaned_data)
    except Ministerio.DoesNotExist:
        raise Http404("Ministério não encontrado.")
    except ValidationError as erro:
        messages.error(request, " ".join(erro.messages))
    else:
        messages.success(request, f"Ministério “{ministerio.nome}” alterado.")
    return redirect(volta)


@coordenador_required
@require_POST
def inativar_ministerio(request, ministerio_id):
    return _mudar_situacao(
        request, ministerio_id, services.inativar_ministerio, "Ministério “{}” inativado.", "ministerios"
    )


@coordenador_required
@require_POST
def reativar_ministerio(request, ministerio_id):
    return _mudar_situacao(
        request, ministerio_id, services.reativar_ministerio, "Ministério “{}” reativado.", "ministerios"
    )


@coordenador_required
@require_POST
def excluir_ministerio(request, ministerio_id):
    return _mudar_situacao(
        request, ministerio_id, services.excluir_ministerio, "Ministério “{}” excluído.", "ministerios"
    )

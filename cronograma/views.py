from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from acesso.decorators import coordenador_required, formador_required
from cadastros.forms import CicloFiltroForm
from cadastros.models import Ciclo, Formador, Tema
from core.ordenacao import ordenar

from . import services
from .forms import (
    AgendamentoForm,
    EscalacaoForm,
    FormacaoForm,
    HistoricoFormadorForm,
    HistoricoTemaForm,
    SituacaoForm,
)
from .models import Formacao


def _url_do_cronograma(ciclo):
    return f"{reverse('cronograma:cronograma')}?ciclo={ciclo.pk}"


def _ciclo_da_consulta(request):
    """O ciclo do ?ciclo= da URL; sem ele, o ciclo de hoje. Id inválido vira 404."""
    try:
        return services.ciclo_do_cronograma(request.GET.get("ciclo") or None)
    except (Ciclo.DoesNotExist, ValueError):
        raise Http404("Turma não encontrada.")


@coordenador_required
def cronograma(request):
    ciclos = services.listar_ciclos()
    filtro = CicloFiltroForm(request.GET or None, ciclos=ciclos)
    ciclo_id = filtro.cleaned_data["ciclo"] if filtro.is_valid() else None
    ciclo = services.ciclo_do_cronograma(ciclo_id)

    form = AgendamentoForm(
        request.POST or None,
        temas=services.listar_temas(),
        formadores=services.listar_formadores_ativos(),
    )
    if request.method == "POST" and form.is_valid():
        try:
            formacao = services.agendar_formacao(**form.cleaned_data)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, f"Formação de {formacao.data:%d/%m/%Y} agendada.")
            return redirect(_url_do_cronograma(services.ciclo_da_formacao(formacao)))
    return render(
        request,
        "cronograma/cronograma.html",
        {
            "form": form,
            "filtro": filtro,
            "ciclo": ciclo,
            **dict(zip(
                ("formacoes", "ordem_aplicada"),
                ordenar(services.listar_formacoes_do_ciclo(ciclo) if ciclo else [], request.GET.get("ordem"), COLUNAS_CRONOGRAMA),
            )),
            "situacoes": Formacao.Situacao.choices,
        },
    )


@coordenador_required
def editar_formacao(request, formacao_id):
    try:
        formacao = services.buscar_formacao(formacao_id)
    except Formacao.DoesNotExist:
        raise Http404("Formação não encontrada.")
    form = FormacaoForm(
        request.POST or None,
        temas=services.listar_temas(),
        initial={"data": formacao.data, "tema_id": formacao.tema_id, "descricao": formacao.descricao},
    )
    if request.method == "POST" and form.is_valid():
        try:
            formacao = services.editar_formacao(formacao_id, **form.cleaned_data)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, f"Formação de {formacao.data:%d/%m/%Y} alterada.")
            return redirect(_url_do_cronograma(services.ciclo_da_formacao(formacao)))
    return render(request, "cronograma/editar_formacao.html", {"form": form, "formacao": formacao})


@coordenador_required
def escalar_formador(request, formacao_id):
    try:
        formacao = services.buscar_formacao(formacao_id)
    except Formacao.DoesNotExist:
        raise Http404("Formação não encontrada.")

    formadores = services.listar_formadores_ativos()
    form = EscalacaoForm(
        request.POST if request.method == "POST" else request.GET or None,
        formadores=formadores,
    )
    dados = None

    if request.method == "POST" and form.is_valid():
        try:
            formacao, avisos = services.escalar_formador(formacao_id, form.cleaned_data["formador_id"])
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, f"Formador “{formacao.formador}” escalado.")
            for aviso in avisos:
                messages.warning(request, f"Aviso: {aviso.mensagem}")
            return redirect(_url_do_cronograma(services.ciclo_da_formacao(formacao)))
    elif request.method == "GET" and request.GET and form.is_valid():
        try:
            dados = services.dados_para_escalacao(formacao_id, form.cleaned_data["formador_id"])
        except ValidationError as erro:
            form.add_error(None, erro)

    return render(
        request,
        "cronograma/escalar_formador.html",
        {"form": form, "formacao": formacao, "dados": dados},
    )


@coordenador_required
@require_POST
def alterar_situacao(request, formacao_id):
    form = SituacaoForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Selecione uma situação válida.")
        return redirect(reverse("cronograma:cronograma"))

    try:
        formacao = services.alterar_situacao(formacao_id, form.cleaned_data["situacao"])
    except Formacao.DoesNotExist:
        raise Http404("Formação não encontrada.")
    except ValidationError as erro:
        messages.error(request, " ".join(erro.messages))
        return redirect(reverse("cronograma:cronograma"))

    messages.success(request, f"Situação alterada para {formacao.get_situacao_display()}.")
    return redirect(_url_do_cronograma(services.ciclo_da_formacao(formacao)))


def cobertura(request):
    ciclo = _ciclo_da_consulta(request)
    contexto = {"ciclos": services.listar_ciclos(), "ciclo": ciclo, "cobertura": None}
    if ciclo is not None:
        contexto["cobertura"] = services.classificar_cobertura(ciclo)
    return render(request, "cronograma/cobertura.html", contexto)


COLUNAS_HISTORICO_TEMAS = {"data": lambda formacao: formacao.data, "tema": lambda formacao: formacao.tema.nome}
COLUNAS_HISTORICO_FORMADORES = {"data": lambda formacao: formacao.data, "formador": lambda formacao: formacao.formador.nome}
COLUNAS_MEU_CRONOGRAMA = {
    "data": lambda formacao: formacao.data,
    "tema": lambda formacao: formacao.titulo,
    "apostila": lambda formacao: formacao.tema.rotulo if formacao.tema else None,
    "formador": lambda formacao: formacao.formador.nome if formacao.formador else None,
    "situacao": lambda formacao: formacao.get_situacao_display(),
}
COLUNAS_CRONOGRAMA = {
    "data": lambda formacao: formacao.data,
    "tema": lambda formacao: formacao.titulo,
    "formador": lambda formacao: formacao.formador.nome if formacao.formador else None,
    "situacao": lambda formacao: formacao.get_situacao_display(),
}


@require_GET
def historico(request):
    if not request.user.is_coordenador:
        return _historico_do_formador(request)
    formadores = services.listar_formadores()
    temas = services.listar_temas()
    formador_form = HistoricoFormadorForm(request.GET or None, formadores=formadores)
    tema_form = HistoricoTemaForm(request.GET or None, temas=temas)
    formador = None
    tema = None
    historico_temas = None
    historico_formadores = None
    ordem_temas = ordem_formadores = ""

    if formador_form.is_valid() and formador_form.cleaned_data["formador_id"]:
        try:
            formador = services.buscar_formador(formador_form.cleaned_data["formador_id"])
        except Formador.DoesNotExist:
            raise Http404("Formador não encontrado.")
        historico_temas, ordem_temas = ordenar(
            services.historico_temas_por_formador(formador.pk), request.GET.get("ordem"), COLUNAS_HISTORICO_TEMAS
        )

    if tema_form.is_valid() and tema_form.cleaned_data["tema_id"]:
        try:
            tema = services.buscar_tema(tema_form.cleaned_data["tema_id"])
        except Tema.DoesNotExist:
            raise Http404("Tema não encontrado.")
        historico_formadores, ordem_formadores = ordenar(
            services.historico_formadores_por_tema(tema.pk), request.GET.get("ordem2"), COLUNAS_HISTORICO_FORMADORES
        )

    return render(
        request,
        "cronograma/historico.html",
        {
            "formador_form": formador_form,
            "tema_form": tema_form,
            "formador": formador,
            "tema": tema,
            "historico_temas": historico_temas,
            "historico_formadores": historico_formadores,
            "ordem_aplicada": ordem_temas,
            "ordem2_aplicada": ordem_formadores,
        },
    )


def _historico_do_formador(request):
    """O formador vê só os temas que ele mesmo já ministrou."""
    formador = services.formador_do_usuario(request.user.pk)
    historico_temas, ordem = ordenar(
        services.historico_temas_por_formador(formador.pk) if formador else [],
        request.GET.get("ordem"),
        COLUNAS_HISTORICO_TEMAS,
    )
    return render(
        request,
        "cronograma/historico.html",
        {"so_o_proprio": True, "formador": formador, "historico_temas": historico_temas, "ordem_aplicada": ordem},
    )


@coordenador_required
def exportar(request):
    ano, mes = services.mes_da_exportacao(request.GET.get("mes"))
    texto = services.exportar_cronograma_do_mes(ano, mes)
    return render(request, "cronograma/exportar.html", {"mes": f"{ano:04d}-{mes:02d}", "texto": texto})


@coordenador_required
def carga(request):
    ciclo = _ciclo_da_consulta(request)
    contexto = {"ciclos": services.listar_ciclos(), "ciclo": ciclo, "carga": None}
    if ciclo is not None:
        contexto["carga"], contexto["ordem_aplicada"] = ordenar(
            services.carga_por_formador(ciclo),
            request.GET.get("ordem"),
            {"formador": lambda par: par[0].nome, "total": lambda par: par[1]},
        )
        # A barra é proporcional ao maior total, qualquer que seja a ordem da tabela.
        contexto["maior_carga"] = max((total for _, total in contexto["carga"]), default=0)
    return render(request, "cronograma/carga.html", contexto)


@formador_required
@require_GET
def meu_cronograma(request):
    """O cronograma do ciclo para o formador, somente leitura."""
    ciclos = services.listar_ciclos()
    filtro = CicloFiltroForm(request.GET or None, ciclos=ciclos)
    ciclo_id = filtro.cleaned_data["ciclo"] if filtro.is_valid() else None
    ciclo = services.ciclo_do_cronograma(ciclo_id)
    formador = services.formador_do_usuario(request.user.pk)
    formacoes = services.listar_formacoes_do_ciclo(ciclo) if ciclo else []
    minhas = services.datas_do_formador(formador, formacoes) if formador else []
    formacoes, ordem = ordenar(formacoes, request.GET.get("ordem"), COLUNAS_MEU_CRONOGRAMA)
    return render(
        request,
        "cronograma/meu_cronograma.html",
        {
            "filtro": filtro,
            "ciclo": ciclo,
            "formador": formador,
            "formacoes": formacoes,
            "minhas": minhas,
            "ordem_aplicada": ordem,
        },
    )


@coordenador_required
def trocar_formador(request, formacao_id):
    try:
        formacao = services.buscar_formacao(formacao_id)
    except Formacao.DoesNotExist:
        raise Http404("Formação não encontrada.")

    form = EscalacaoForm(request.POST or None, formadores=services.listar_formadores_ativos())
    if request.method == "POST" and form.is_valid():
        try:
            formacao, avisos = services.trocar_formador(formacao_id, form.cleaned_data["formador_id"])
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, f"Formador trocado para “{formacao.formador}”.")
            for aviso in avisos:
                messages.warning(request, f"Aviso: {aviso.mensagem}")
            return redirect(_url_do_cronograma(services.ciclo_da_formacao(formacao)))
    return render(
        request,
        "cronograma/trocar_formador.html",
        {"form": form, "formacao": formacao, "trocas": services.trocas_da_formacao(formacao_id)},
    )

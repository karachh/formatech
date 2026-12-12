from datetime import date

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from acesso.decorators import coordenador_required, formador_required
from cadastros.forms import CicloFiltroForm
from cadastros.models import Ciclo, Formador, Tema
from core import desfazer
from core.ordenacao import ordenar

from . import desfazer as desfazer_cronograma
from . import services
from .forms import (
    AgendamentoForm,
    EscalacaoForm,
    FormacaoForm,
    HistoricoFormadorForm,
    HistoricoTemaForm,
    SituacaoForm,
    grupos_de_tema,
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


def _destino(request, padrao=None):
    """O ?next= (do POST ou da URL) se for deste site; senão, o padrão (o cronograma)."""
    destino = request.POST.get("next") or request.GET.get("next")
    if destino and url_has_allowed_host_and_scheme(
        destino, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return destino
    return padrao or reverse("cronograma:cronograma")


def _consulta(request, **trocas):
    """A consulta atual com alguns parâmetros trocados (None tira o parâmetro)."""
    consulta = request.GET.copy()
    for chave, valor in trocas.items():
        consulta.pop(chave, None)
        if valor is not None:
            consulta[chave] = valor
    return f"?{consulta.urlencode()}" if consulta else "?"


# As visões do cronograma: os mesmos dados, de jeitos diferentes (?visao=).
VISOES = [("lista", "Lista"), ("calendario", "Calendário"), ("grade", "Grade")]


def _data_da_consulta(valor):
    try:
        return date.fromisoformat(valor) if valor else None
    except ValueError:
        return None


@coordenador_required
def cronograma(request):
    ciclos = services.listar_ciclos()
    filtro = CicloFiltroForm(request.GET or None, ciclos=ciclos)
    ciclo_id = filtro.cleaned_data["ciclo"] if filtro.is_valid() else None
    ciclo = services.ciclo_do_cronograma(ciclo_id)
    temas = services.listar_temas()

    # ?data= (o "+" do calendário) e ?tema= (o link de um buraco) já abrem o diálogo preenchido.
    inicial = {}
    if data := _data_da_consulta(request.GET.get("data")):
        inicial["data"] = data
        if not ciclo_id:  # Vindo do calendário do início: mostra a turma daquela data.
            ciclo = services.ciclo_da_data(data) or ciclo
    if request.GET.get("tema", "").isdigit():
        inicial["tema_id"] = request.GET["tema"]
    form = AgendamentoForm(
        request.POST or None,
        initial=inicial,
        temas=temas,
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

    visao = request.GET.get("visao")
    if visao not in dict(VISOES):
        visao = VISOES[0][0]
    formacoes, ordem = ordenar(
        services.listar_formacoes_do_ciclo(ciclo) if ciclo else [], request.GET.get("ordem"), COLUNAS_CRONOGRAMA
    )
    contexto = {
        "form": form,
        "abrir_agendar": bool(form.errors or inicial),
        "filtro": filtro,
        "ciclo": ciclo,
        "ha_ciclos": bool(ciclos),
        "formacoes": formacoes,
        "ordem_aplicada": ordem,
        "buracos": services.buracos_da_turma(ciclo),
        "visao": visao,
        "visoes": [
            {"chave": chave, "rotulo": rotulo, "url": _consulta(request, visao=chave, data=None, tema=None), "atual": chave == visao}
            for chave, rotulo in VISOES
        ],
        "grupos_de_tema": grupos_de_tema(temas),
        "aqui": request.get_full_path(),
    }
    if visao == "calendario" and ciclo:
        hoje = timezone.localdate()
        cal = services.calendario_do_mes(request.GET.get("mes") or services.mes_do_calendario(ciclo, hoje), hoje)
        cal["url_anterior"] = _consulta(request, mes=cal["anterior"]["valor"], data=None, tema=None)
        cal["url_proximo"] = _consulta(request, mes=cal["proximo"]["valor"], data=None, tema=None)
        cal["url_hoje"] = _consulta(request, mes=None, data=None, tema=None)
        contexto["calendario"] = cal
    if visao == "grade" and ciclo:
        contexto["grade"] = services.grade_do_ciclo(ciclo)
    return render(request, "cronograma/cronograma.html", contexto)


@coordenador_required
@require_POST
def soltar_formador(request):
    """Formador arrastado para uma data da grade. Aviso (RN001) aparece depois de gravar."""
    destino = _destino(request)
    ids, formacao_id = _ids_do_post(request), request.POST.get("destino", "")
    if not ids or not formacao_id.isdigit():
        messages.warning(request, "Solte um formador sobre uma data da grade.")
        return redirect(destino)
    try:
        anterior_id = services.buscar_formacao(int(formacao_id)).formador_id
        formacao, avisos, acao = services.soltar_formador(int(formacao_id), ids[0])
    except Formacao.DoesNotExist:
        messages.error(request, "Formação não encontrada.")
    except ValidationError as erro:
        messages.error(request, " ".join(erro.messages))
    else:
        quando = f"{formacao.data:%d/%m/%Y}"
        if acao == "escalado":
            texto = f"Formador “{formacao.formador}” escalado em {quando}."
            dados = desfazer_cronograma.dados_de_escalacao(formacao.pk, formacao.formador_id)
        else:
            texto = f"Formador trocado para “{formacao.formador}” em {quando}."
            dados = desfazer_cronograma.dados_de_troca(formacao.pk, anterior_id, formacao.formador_id)
        desfazer.oferecer(request, texto, reverse("cronograma:desfazer"), dados)
        for aviso in avisos:
            messages.warning(request, f"Aviso: {aviso.mensagem}")
    return redirect(destino)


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
            # Da edição na linha, volta para a mesma tela (com turma, visão e ordem).
            return redirect(_destino(request, _url_do_cronograma(services.ciclo_da_formacao(formacao))))
    return render(
        request,
        "cronograma/editar_formacao.html",
        {"form": form, "formacao": formacao, "voltar": _destino(request)},
    )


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
            desfazer.oferecer(
                request,
                f"Formador “{formacao.formador}” escalado.",
                reverse("cronograma:desfazer"),
                desfazer_cronograma.dados_de_escalacao(formacao.pk, formacao.formador_id),
            )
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
        {
            "form": form,
            "formacao": formacao,
            "dados": dados,
            "seletor": services.selos_do_seletor(formacao),
            "marcado": str(form["formador_id"].value() or ""),
        },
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


def _ids_do_post(request):
    """Os ids marcados, como inteiros e sem repetição; o que não é número é ignorado."""
    return list(dict.fromkeys(int(valor) for valor in request.POST.getlist("ids") if valor.isdigit()))


def _formacoes(n):
    return "1 formação" if n == 1 else f"{n} formações"


@coordenador_required
@require_POST
def alterar_situacao_em_lote(request):
    destino = _destino(request)
    ids = _ids_do_post(request)
    if not ids:
        messages.warning(request, "Nenhum item selecionado.")
        return redirect(destino)
    form = SituacaoForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Selecione uma situação válida.")
        return redirect(destino)

    situacao = form.cleaned_data["situacao"]
    alteradas = nao_encontradas = 0
    anteriores = {}
    try:
        with transaction.atomic():  # NFR001: ou todas mudam, ou nenhuma.
            for formacao_id in ids:
                try:
                    antes = services.buscar_formacao(formacao_id).situacao
                    services.alterar_situacao(formacao_id, situacao)
                    if antes != situacao:
                        anteriores[formacao_id] = antes
                except Formacao.DoesNotExist:
                    nao_encontradas += 1
                else:
                    alteradas += 1
    except ValidationError as erro:
        messages.error(request, " ".join(erro.messages))
        return redirect(destino)

    if alteradas:
        rotulo = Formacao.Situacao(situacao).label.lower()
        marcadas = "marcada" if alteradas == 1 else "marcadas"
        texto = f"{_formacoes(alteradas)} {marcadas} como {rotulo}{'' if alteradas == 1 else 's'}."
        if anteriores:
            desfazer.oferecer(
                request, texto, reverse("cronograma:desfazer"), desfazer_cronograma.dados_de_situacao(situacao, anteriores)
            )
        else:
            messages.success(request, texto)
    if nao_encontradas:
        messages.warning(
            request,
            f"{_formacoes(nao_encontradas)} não {'foi encontrada' if nao_encontradas == 1 else 'foram encontradas'}.",
        )
    return redirect(destino)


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
    ciclo = services.ciclo_do_mes(ano, mes)
    return render(
        request,
        "cronograma/exportar.html",
        {
            "mes": f"{ano:04d}-{mes:02d}",
            "nome_do_mes": f"{services.MESES[mes - 1]} de {ano}",
            "texto": services.exportar_cronograma_do_mes(ano, mes),
            "tem_formacoes": services.ha_formacoes_no_mes(ano, mes),
            "ciclo": ciclo,
            # RN001: os buracos avisam antes de mandar para o grupo, mas não impedem copiar.
            "buracos": services.buracos_da_turma(ciclo),
        },
    )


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
    visao = request.GET.get("visao") if request.GET.get("visao") == "grade" else "lista"
    return render(
        request,
        "cronograma/meu_cronograma.html",
        {
            "visao": visao,
            "visoes": [
                {"chave": chave, "rotulo": rotulo, "url": _consulta(request, visao=chave), "atual": chave == visao}
                for chave, rotulo in VISOES
                if chave != "calendario"
            ],
            "grade": services.grade_do_ciclo(ciclo) if visao == "grade" and ciclo else None,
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
        anterior_id = formacao.formador_id
        try:
            formacao, avisos = services.trocar_formador(formacao_id, form.cleaned_data["formador_id"])
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            desfazer.oferecer(
                request,
                f"Formador trocado para “{formacao.formador}”.",
                reverse("cronograma:desfazer"),
                desfazer_cronograma.dados_de_troca(formacao.pk, anterior_id, formacao.formador_id),
            )
            for aviso in avisos:
                messages.warning(request, f"Aviso: {aviso.mensagem}")
            return redirect(_url_do_cronograma(services.ciclo_da_formacao(formacao)))
    return render(
        request,
        "cronograma/trocar_formador.html",
        {
            "form": form,
            "formacao": formacao,
            "trocas": services.trocas_da_formacao(formacao_id),
            "seletor": [s for s in services.selos_do_seletor(formacao) if s.formador.pk != formacao.formador_id],
            "marcado": str(form["formador_id"].value() or ""),
        },
    )


@coordenador_required
@require_POST
def desfazer_acao(request):
    """Desfaz a última ação do cronograma do token; o token só vale uma vez."""
    destino = _destino(request)
    dados = desfazer.consumir(request, request.POST.get("token"))
    if dados is None:
        messages.warning(request, "Não dá mais para desfazer.")
        return redirect(destino)
    try:
        with transaction.atomic():  # NFR001
            texto = desfazer_cronograma.desfazer(dados)
    except desfazer_cronograma.NaoDaMaisParaDesfazer as erro:
        messages.warning(request, erro.mensagem)
    else:
        messages.success(request, texto)
    return redirect(destino)

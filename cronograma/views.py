from datetime import date

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404, QueryDict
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
    CompromissoForm,
    EscalacaoForm,
    FormacaoForm,
    HistoricoFormadorForm,
    HistoricoTemaForm,
    SituacaoForm,
    grupos_de_tema,
)
from .models import Compromisso, Formacao


def _url_do_cronograma(ciclo):
    """O cronograma da turma; sem turma (item sem data), o quadro "Sem data"."""
    if ciclo is None:
        return f"{reverse('cronograma:cronograma')}#sem-data"
    return f"{reverse('cronograma:cronograma')}?ciclo={ciclo.pk}"


def _inicial_da_formacao(formacao):
    return {"data": formacao.data, "tema_id": formacao.tema_id, "descricao": formacao.descricao}


def _inicial_do_compromisso(compromisso):
    campos = ("descricao", "inicio", "fim", "horario", "local", "etiqueta")
    return {campo: getattr(compromisso, campo) for campo in campos}


def _forms_sem_data(itens, temas):
    """[(item, form)]: o form de edição de cada item do quadro "Sem data", para o diálogo "Agendar data".

    O auto_id próprio evita ids repetidos entre os diálogos; os nomes dos campos não mudam,
    então o envio vai para a mesma tela de edição.
    """
    forms = []
    for item in itens:
        if item.tipo == "formacao":
            form = FormacaoForm(initial=_inicial_da_formacao(item), temas=temas, auto_id=f"sd-f{item.pk}-%s")
        else:
            form = CompromissoForm(initial=_inicial_do_compromisso(item), auto_id=f"sd-c{item.pk}-%s")
        forms.append((item, form))
    return forms


def _url_do_compromisso(compromisso):
    """O calendário no mês do compromisso (feriado pode cair fora de turma); sem data, o quadro "Sem data"."""
    if compromisso.inicio is None:
        return _url_do_cronograma(None)
    consulta = QueryDict(mutable=True)
    if ciclo := services.ciclo_da_data(compromisso.inicio):
        consulta["ciclo"] = ciclo.pk
    consulta["mes"] = f"{compromisso.inicio:%Y-%m}"
    return f"{reverse('cronograma:cronograma')}?{consulta.urlencode()}#calendario"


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
VISOES = [("lista", "Lista"), ("calendario", "Calendário"), ("cobertura", "Cobertura")]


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
    # Os dois diálogos de "Agendar" postam aqui; o campo "tipo" diz qual foi enviado.
    outro = request.method == "POST" and request.POST.get("tipo") == "compromisso"
    form = AgendamentoForm(
        request.POST if request.method == "POST" and not outro else None,
        initial=inicial,
        temas=temas,
        formadores=services.listar_formadores_ativos(),
    )
    form_outro = CompromissoForm(
        request.POST if outro else None, prefix="outro", initial={"inicio": inicial.get("data")}
    )
    if outro and form_outro.is_valid():
        try:
            compromisso = services.agendar_compromisso(**form_outro.cleaned_data)
        except ValidationError as erro:
            form_outro.add_error(None, erro)
        else:
            messages.success(request, f"Compromisso {compromisso.quando} agendado.")
            return redirect(_url_do_compromisso(compromisso))
    if request.method == "POST" and not outro and form.is_valid():
        try:
            formacao = services.agendar_formacao(**form.cleaned_data)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, f"Formação {formacao.quando} agendada.")
            return redirect(_url_do_cronograma(services.ciclo_da_formacao(formacao)))

    visao = request.GET.get("visao")
    if visao not in dict(VISOES):
        visao = "calendario"
    itens, ordem = ordenar(services.itens_da_lista(ciclo) if ciclo else [], request.GET.get("ordem"), COLUNAS_CRONOGRAMA)
    contexto = {
        "form": form,
        "form_outro": form_outro,
        "abrir_agendar": bool(form.errors or (inicial and not outro)),
        "abrir_outro": bool(form_outro.errors),
        "itens": itens,
        "sem_data": _forms_sem_data(services.pendentes_sem_data(), temas),
        "filtro": filtro,
        "ciclo": ciclo,
        "ha_ciclos": bool(ciclos),
        "formacoes": [item for item in itens if item.tipo == "formacao"],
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
    hoje = timezone.localdate()
    contexto["url_exportar"] = reverse("cronograma:exportar")
    if ciclo:
        # "Exportar o mês" leva o mês que o calendário mostra (ou abriria).
        ano, mes = services.mes_da_exportacao(request.GET.get("mes") or services.mes_do_calendario(ciclo, hoje))
        contexto["url_exportar"] += f"?mes={ano:04d}-{mes:02d}"
    if visao == "cobertura" and ciclo:
        contexto["cobertura"] = services.classificar_cobertura(ciclo)
    if visao == "calendario" and ciclo:
        cal = services.calendario_do_mes(request.GET.get("mes") or services.mes_do_calendario(ciclo, hoje), hoje)
        cal["url_anterior"] = _consulta(request, mes=cal["anterior"]["valor"], data=None, tema=None)
        cal["url_proximo"] = _consulta(request, mes=cal["proximo"]["valor"], data=None, tema=None)
        # Mês explícito: sem ele, turma fora de andamento abriria no primeiro mês dela.
        cal["url_hoje"] = _consulta(request, mes=f"{hoje:%Y-%m}", data=None, tema=None)
        # O seletor de mês é um form GET: leva junto turma, visão e ordem.
        cal["manter"] = [(chave, valor) for chave, valor in request.GET.items() if chave not in ("mes", "data", "tema")]
        contexto["calendario"] = cal
    return render(request, "cronograma/cronograma.html", contexto)


@coordenador_required
def editar_formacao(request, formacao_id):
    try:
        formacao = services.buscar_formacao(formacao_id)
    except Formacao.DoesNotExist:
        raise Http404("Formação não encontrada.")
    form = FormacaoForm(
        request.POST or None,
        temas=services.listar_temas(),
        initial=_inicial_da_formacao(formacao),
    )
    if request.method == "POST" and form.is_valid():
        try:
            formacao = services.editar_formacao(formacao_id, **form.cleaned_data)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, f"Formação {formacao.quando} alterada.")
            # Da edição na linha, volta para a mesma tela (com turma, visão e ordem).
            return redirect(_destino(request, _url_do_cronograma(services.ciclo_da_formacao(formacao))))
    return render(
        request,
        "cronograma/editar_formacao.html",
        {"form": form, "formacao": formacao, "voltar": _destino(request)},
    )


@coordenador_required
@require_POST
def excluir_formacao(request, formacao_id):
    try:
        formacao = services.buscar_formacao(formacao_id)
    except Formacao.DoesNotExist:
        raise Http404("Formação não encontrada.")
    ciclo = services.ciclo_da_formacao(formacao)
    padrao = _url_do_cronograma(ciclo) if ciclo else None
    try:
        services.excluir_formacao(formacao_id)
    except ValidationError as erro:
        messages.error(request, erro.message)
    else:
        messages.success(request, f"Formação {formacao.quando} excluída.")
    return redirect(_destino(request, padrao))


def _buscar_compromisso(compromisso_id):
    try:
        return services.buscar_compromisso(compromisso_id)
    except Compromisso.DoesNotExist:
        raise Http404("Compromisso não encontrado.")


@coordenador_required
def editar_compromisso(request, compromisso_id):
    compromisso = _buscar_compromisso(compromisso_id)
    form = CompromissoForm(request.POST or None, initial=_inicial_do_compromisso(compromisso))
    if request.method == "POST" and form.is_valid():
        try:
            compromisso = services.editar_compromisso(compromisso_id, **form.cleaned_data)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, f"Compromisso {compromisso.quando} alterado.")
            return redirect(_destino(request, _url_do_compromisso(compromisso)))
    return render(
        request,
        "cronograma/editar_compromisso.html",
        {"form": form, "compromisso": compromisso, "voltar": _destino(request)},
    )


@coordenador_required
@require_POST
def excluir_compromisso(request, compromisso_id):
    compromisso = _buscar_compromisso(compromisso_id)
    services.excluir_compromisso(compromisso.pk)
    messages.success(request, f"Compromisso {compromisso.quando} excluído.")
    return redirect(_destino(request))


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
    """Endereço antigo: a cobertura virou uma visão do cronograma (o decorator de lá barra o formador)."""
    consulta = QueryDict(mutable=True)
    consulta["visao"] = "cobertura"
    if request.GET.get("ciclo"):
        consulta["ciclo"] = request.GET["ciclo"]
    return redirect(f"{reverse('cronograma:cronograma')}?{consulta.urlencode()}")


COLUNAS_HISTORICO_TEMAS = {"data": lambda formacao: formacao.data, "tema": lambda formacao: formacao.tema.nome}
COLUNAS_HISTORICO_FORMADORES = {"data": lambda formacao: formacao.data, "formador": lambda formacao: formacao.formador.nome}
COLUNAS_MEU_CRONOGRAMA = {
    "data": lambda formacao: formacao.data,
    "tema": lambda formacao: formacao.titulo,
    "apostila": lambda formacao: formacao.tema.rotulo if formacao.tema else None,
    "formador": lambda formacao: formacao.formador.nome if formacao.formador else None,
    "situacao": lambda formacao: formacao.get_situacao_display(),
}
# A lista do cronograma junta formações e compromissos: no compromisso, a situação dá lugar à etiqueta.
COLUNAS_CRONOGRAMA = {
    "data": services.data_do_item,
    "tema": lambda item: item.titulo,
    "formador": lambda item: item.formador.nome if getattr(item, "formador", None) else None,
    "situacao": lambda item: item.get_situacao_display() if item.tipo == "formacao" else item.get_etiqueta_display(),
}


@require_GET
def historico(request):
    if not request.user.is_coordenador:
        # O formador vê os temas que ministrou no próprio cronograma.
        return redirect(reverse("cronograma:meu_cronograma") + "#ministrados")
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
    ministrados, ordem2 = ordenar(
        services.historico_temas_por_formador(formador.pk) if formador else [],
        request.GET.get("ordem2"),
        COLUNAS_HISTORICO_TEMAS,
    )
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
            "ministrados": ministrados,
            "ordem2_aplicada": ordem2,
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

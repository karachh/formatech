from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme, urlencode
from django.views.decorators.http import require_POST

from acesso.decorators import coordenador_para_gravar, coordenador_required
from core.ordenacao import ordenar
from responsabilidades import services as responsabilidades

from . import services
from .forms import (
    CicloFiltroForm,
    CicloForm,
    FormadorForm,
    IndicadoFiltroForm,
    IndicadoForm,
    PerseveranteForm,
    TemaForm,
)
from .models import ENCONTROS, Ciclo, Formador, Indicado, Perseverante, Tema


COLUNAS_CICLOS = {
    "nome": lambda ciclo: ciclo.nome,
    "inicio": lambda ciclo: ciclo.inicio,
    "fim": lambda ciclo: ciclo.fim,
    "situacao": lambda ciclo: ciclo.get_situacao_display(),
}
COLUNAS_TEMAS = {
    "nome": lambda tema: tema.nome,
    "tipo": lambda tema: tema.get_tipo_display(),
    "rotulo": lambda tema: tema.rotulo,
}
COLUNAS_FORMADORES = {
    "nome": lambda formador: formador.nome,
    "inicio_servico": lambda formador: formador.inicio_servico,
    "ff1": lambda formador: formador.ff1,
    "ff2": lambda formador: formador.ff2,
    "especialidade": lambda formador: formador.especialidade,
    "situacao": lambda formador: formador.ativo,
    "usuario": lambda formador: formador.usuario.username if formador.usuario else None,
    "frentes": lambda formador: ", ".join(frente.nome for frente in formador.frentes_da_turma),
    "carga": lambda formador: formador.carga,
}
COLUNAS_PERSEVERANTES = {
    "nome": lambda participante: participante.nome,
    "situacao": lambda participante: participante.ativo,
    "responsavel": lambda participante: participante.responsavel.nome if participante.responsavel else None,
}
MAX_FRENTES_NA_LISTA = 3


def _ordenada(request, itens, colunas, padrao=None):
    """Lista na ordem pedida pela coluna e a ordem aplicada, para o template marcar a seta."""
    return ordenar(itens, request.GET.get("ordem"), colunas, padrao)


def _url_perseverantes(ciclo_id):
    return f"{reverse('cadastros:perseverantes')}?ciclo={ciclo_id}"


def _proximo(request, padrao):
    """O `next` do formulário, se for deste site; senão, a tela padrão."""
    destino = request.POST.get("next") or request.GET.get("next")
    if destino and url_has_allowed_host_and_scheme(
        destino, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return destino
    return padrao


def _ids_marcados(request):
    """Os ids marcados na tabela. O que não for número é ignorado."""
    ids = []
    for valor in request.POST.getlist("ids"):
        try:
            ids.append(int(valor))
        except (TypeError, ValueError):
            continue
    return ids


def _em_lote(request, servico, nao_existe, feito):
    """Chama o serviço para cada id marcado, tudo numa transação só (NFR001), e resume em messages.

    `feito(n)` monta o resumo: "3 formadores inativados". O que o serviço recusa (ValidationError)
    e o id que não existe mais não interrompem o lote; viram aviso.
    """
    ids = _ids_marcados(request)
    if not ids:
        messages.warning(request, "Nenhum item selecionado.")
        return
    feitos, recusas, sumidos = 0, [], 0
    with transaction.atomic():
        for item_id in ids:
            try:
                servico(item_id)
            except nao_existe:
                sumidos += 1
            except ValidationError as erro:
                recusas.extend(erro.messages)
            else:
                feitos += 1
    if feitos:
        messages.success(request, feito(feitos))
    if recusas:
        messages.warning(request, " ".join(recusas))
    if sumidos:
        messages.warning(
            request,
            "1 item não foi encontrado." if sumidos == 1 else f"{sumidos} itens não foram encontrados.",
        )


def _contagem(n, singular, plural):
    return f"{n} {singular if n == 1 else plural}"


@coordenador_para_gravar
def ciclos(request):
    form = CicloForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            ciclo = services.abrir_ciclo(**form.cleaned_data)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, f"Turma “{ciclo}” cadastrada.")
            return redirect("cadastros:ciclos")
    lista, ordem = _ordenada(request, services.listar_ciclos(), COLUNAS_CICLOS)
    return render(request, "cadastros/ciclos.html", {"form": form, "ciclos": lista, "ordem_aplicada": ordem})


@coordenador_required
def editar_ciclo(request, ciclo_id):
    try:
        ciclo = services.buscar_ciclo(ciclo_id)
    except Ciclo.DoesNotExist:
        raise Http404("Turma não encontrada.")
    form = CicloForm(
        request.POST or None,
        initial={"nome": ciclo.nome, "inicio": ciclo.inicio, "fim": ciclo.fim},
        datas_editaveis=ciclo.datas_editaveis,
    )
    if request.method == "POST" and form.is_valid():
        try:
            ciclo = services.editar_ciclo(ciclo_id, **form.cleaned_data)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, f"Turma “{ciclo}” alterada.")
            return redirect("cadastros:ciclos")
    return render(request, "cadastros/editar_ciclo.html", {"form": form, "ciclo": ciclo})


@coordenador_required
@require_POST
def encerrar_ciclo(request, ciclo_id):
    try:
        ciclo = services.encerrar_ciclo(ciclo_id)
    except Ciclo.DoesNotExist:
        raise Http404("Turma não encontrada.")
    except ValidationError as erro:
        messages.error(request, erro.message)
    else:
        messages.success(request, f"Turma “{ciclo}” encerrada.")
    return redirect("cadastros:ciclos")


@coordenador_required
@require_POST
def excluir_ciclo(request, ciclo_id):
    try:
        ciclo = services.excluir_ciclo(ciclo_id)
    except Ciclo.DoesNotExist:
        raise Http404("Turma não encontrada.")
    except ValidationError as erro:
        messages.error(request, erro.message)
    else:
        messages.success(request, f"Turma “{ciclo}” excluída.")
    return redirect("cadastros:ciclos")


@coordenador_required
def temas(request):
    form = TemaForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            tema = services.cadastrar_tema(**form.cleaned_data)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, f"Tema “{tema}” cadastrado.")
            return redirect("cadastros:temas")
    # Por padrão, na ordem da apostila; os opcionais (sem rótulo) vão para o fim.
    lista, ordem = _ordenada(request, services.listar_temas(), COLUNAS_TEMAS, padrao="rotulo")
    return render(
        request,
        "cadastros/temas.html",
        {
            "form": form,
            "temas": lista,
            "grupos": services.agrupar_temas_por_apostila(lista),
            "ordem_aplicada": ordem,
            "tipos": Tema.Tipo.choices,
        },
    )


@coordenador_required
def editar_tema(request, tema_id):
    try:
        tema = services.buscar_tema(tema_id)
    except Tema.DoesNotExist:
        raise Http404("Tema não encontrado.")
    form = TemaForm(
        request.POST or None,
        initial={"nome": tema.nome, "tipo": tema.tipo, "rotulo": tema.rotulo},
    )
    if request.method == "POST" and form.is_valid():
        try:
            tema = services.editar_tema(tema_id, **form.cleaned_data)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, f"Tema “{tema}” alterado.")
            return redirect(_proximo(request, reverse("cadastros:temas")))
    return render(request, "cadastros/editar_tema.html", {"form": form, "tema": tema})


@coordenador_required
@require_POST
def excluir_tema(request, tema_id):
    try:
        tema = services.excluir_tema(tema_id)
    except Tema.DoesNotExist:
        raise Http404("Tema não encontrado.")
    except ValidationError as erro:
        messages.error(request, erro.message)
    else:
        messages.success(request, f"Tema “{tema}” excluído.")
    return redirect(_proximo(request, reverse("cadastros:temas")))


@coordenador_required
def formadores(request):
    form = FormadorForm(request.POST or None, usuarios=services.listar_usuarios_formadores())
    if request.method == "POST" and form.is_valid():
        try:
            formador = services.cadastrar_formador(**form.cleaned_data)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, f"Formador “{formador}” cadastrado.")
            return redirect("cadastros:formadores")
    lista, ordem = _ordenada(request, _formadores_com_responsabilidades(), COLUNAS_FORMADORES)
    return render(
        request,
        "cadastros/formadores.html",
        {
            "form": form,
            "formadores": lista,
            "ordem_aplicada": ordem,
            "aviso_lote": _aviso_inativar_em_lote(lista),
        },
    )


def _formadores_com_responsabilidades():
    """Os formadores com as frentes e a carga da turma de hoje, em duas consultas (sem consulta por linha)."""
    lista = list(services.listar_formadores())
    hoje = timezone.localdate()
    ciclo = services.buscar_ciclo_da_data(hoje)
    frentes, carga = {}, {}
    if ciclo:
        frentes = responsabilidades.frentes_por_formador(ciclo.pk)
        da_turma = responsabilidades.responsabilidades_do_ciclo(ciclo.pk, hoje)
        carga = {linha["formador"].pk: linha["carga"] for linha in da_turma["formadores"]}
    for formador in lista:
        formador.frentes_da_turma = frentes.get(formador.pk, [])
        formador.frentes_visiveis = formador.frentes_da_turma[:MAX_FRENTES_NA_LISTA]
        formador.frentes_a_mais = len(formador.frentes_da_turma) - len(formador.frentes_visiveis)
        formador.carga = carga.get(formador.pk, 0)
        formador.aviso_inativar = _aviso_inativar(formador)
    return lista


def _aviso_inativar(formador):
    """RN010: aviso, nunca bloqueio. Texto do diálogo de confirmação (vazio se não há perseverantes)."""
    if not formador.carga:
        return ""
    plural = formador.carga != 1
    return (
        f"{formador.nome} acompanha {_contagem(formador.carga, 'perseverante', 'perseverantes')}; "
        f"{'eles ficam' if plural else 'ele fica'} sem responsável até você redistribuir."
    )


def _aviso_inativar_em_lote(formadores):
    """O diálogo do lote não sabe quem está marcado, então cita todos os que têm perseverantes."""
    com_carga = [f"{f.nome} ({f.carga})" for f in formadores if f.carga and f.ativo]
    if not com_carga:
        return ""
    return (
        f"Quem acompanha perseverantes: {', '.join(com_carga)}. Se estiver entre os selecionados, "
        "esses perseverantes ficam sem responsável até você redistribuir."
    )


@coordenador_required
def editar_formador(request, formador_id):
    try:
        formador = services.buscar_formador(formador_id)
    except Formador.DoesNotExist:
        raise Http404("Formador não encontrado.")
    form = FormadorForm(
        request.POST or None,
        usuarios=services.listar_usuarios_formadores(),
        initial={
            "nome": formador.nome,
            "inicio_servico": formador.inicio_servico,
            "ff1": formador.ff1,
            "ff2": formador.ff2,
            "usuario_id": formador.usuario_id,
            "especialidade": formador.especialidade,
        },
    )
    if request.method == "POST" and form.is_valid():
        try:
            formador = services.editar_formador(formador_id, **form.cleaned_data)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, f"Formador “{formador}” alterado.")
            return redirect(_proximo(request, reverse("cadastros:formadores")))
    ciclo = services.buscar_ciclo_da_data(timezone.localdate())
    frentes = responsabilidades.frentes_do_formador(formador.pk, ciclo.pk) if ciclo else []
    return render(
        request,
        "cadastros/editar_formador.html",
        {"form": form, "formador": formador, "ciclo_atual": ciclo, "frentes": frentes},
    )


@coordenador_required
@require_POST
def inativar_formador(request, formador_id):
    try:
        formador = services.inativar_formador(formador_id)
    except Formador.DoesNotExist:
        raise Http404("Formador não encontrado.")
    except ValidationError as erro:
        messages.error(request, erro.message)
    else:
        messages.success(request, f"Formador “{formador}” inativado.")
    return redirect(_proximo(request, reverse("cadastros:formadores")))


@coordenador_required
@require_POST
def excluir_formador(request, formador_id):
    try:
        formador = services.excluir_formador(formador_id)
    except Formador.DoesNotExist:
        raise Http404("Formador não encontrado.")
    except ValidationError as erro:
        messages.error(request, erro.message)
    else:
        messages.success(request, f"Formador “{formador}” excluído.")
    return redirect(_proximo(request, reverse("cadastros:formadores")))


@coordenador_required
@require_POST
def inativar_formadores(request):
    _em_lote(
        request,
        services.inativar_formador,
        Formador.DoesNotExist,
        lambda n: f"{_contagem(n, 'formador inativado', 'formadores inativados')}.",
    )
    return redirect(_proximo(request, reverse("cadastros:formadores")))


@coordenador_para_gravar
def perseverantes(request):
    ciclos = services.listar_ciclos()
    dados = request.GET.copy()
    if "ciclo" not in dados:
        # Sem escolha na tela, abre na turma em andamento; o select continua livre para trocar.
        atual = services.buscar_ciclo_da_data(timezone.localdate())
        if atual:
            dados["ciclo"] = atual.pk
    filtro = CicloFiltroForm(dados or None, ciclos=ciclos)
    ciclo = None
    participantes = []
    if filtro.is_bound and filtro.is_valid() and filtro.cleaned_data["ciclo"]:
        ciclo = services.buscar_ciclo(filtro.cleaned_data["ciclo"])
        participantes = services.listar_perseverantes(ciclo.pk)
    participantes, escolha, meu_formador = _com_responsavel(request, participantes, ciclo)
    participantes, ordem = _ordenada(request, participantes, COLUNAS_PERSEVERANTES)

    form = PerseveranteForm(
        request.POST or None,
        ciclos=ciclos,
        initial={"ciclo_id": ciclo.pk if ciclo else None},
    )
    if request.method == "POST" and form.is_valid():
        try:
            participante = services.cadastrar_perseverante(**form.cleaned_data)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, f"Perseverante “{participante}” cadastrado.")
            return redirect(_url_perseverantes(participante.ciclo_id))
    return render(
        request,
        "cadastros/perseverantes.html",
        {
            "form": form,
            "ciclos": ciclos,
            "ciclo": ciclo,
            "perseverantes": participantes,
            "ordem_aplicada": ordem,
            "responsavel": escolha,
            "tem_meus": meu_formador is not None,
            "url_ver_todos": f"{_url_perseverantes(ciclo.pk)}&responsavel=todos" if ciclo else "",
        },
    )


def _com_responsavel(request, participantes, ciclo):
    """Põe `responsavel` em cada perseverante (uma consulta) e aplica o filtro ?responsavel=sem|meus."""
    participantes = list(participantes)
    responsaveis = responsabilidades.responsaveis_dos_perseverantes(ciclo.pk) if ciclo else {}
    for participante in participantes:
        participante.responsavel = responsaveis.get(participante.pk)
    meu_formador = services.buscar_formador_do_usuario(request.user.pk)
    escolha = request.GET.get("responsavel", "")
    if escolha == "meus" and meu_formador is None:
        escolha = ""
    if escolha == "sem":
        participantes = [p for p in participantes if p.responsavel is None]
    elif escolha == "meus":
        participantes = [p for p in participantes if p.responsavel == meu_formador]
    return participantes, escolha, meu_formador


@coordenador_required
def editar_perseverante(request, perseverante_id):
    try:
        participante = services.buscar_perseverante(perseverante_id)
    except Perseverante.DoesNotExist:
        raise Http404("Perseverante não encontrado.")
    ciclos = services.listar_ciclos()
    form = PerseveranteForm(
        request.POST or None,
        ciclos=ciclos,
        initial={
            "nome": participante.nome,
            "ciclo_id": participante.ciclo_id,
            "whatsapp": participante.whatsapp,
            "observacoes": participante.observacoes,
        },
    )
    if request.method == "POST" and form.is_valid():
        try:
            participante = services.editar_perseverante(perseverante_id, **form.cleaned_data)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, f"Perseverante “{participante}” alterado.")
            return redirect(_url_perseverantes(participante.ciclo_id))
    return render(
        request,
        "cadastros/editar_perseverante.html",
        {
            "form": form,
            "participante": participante,
            "historico": responsabilidades.historico_do_perseverante(participante.pk),
        },
    )


@coordenador_required
@require_POST
def inativar_perseverante(request, perseverante_id):
    try:
        participante = services.buscar_perseverante(perseverante_id)
    except Perseverante.DoesNotExist:
        raise Http404("Perseverante não encontrado.")
    try:
        services.inativar_perseverante(perseverante_id)
    except ValidationError as erro:
        messages.error(request, erro.message)
    else:
        messages.success(request, f"Perseverante “{participante}” inativado.")
    return redirect(_proximo(request, _url_perseverantes(participante.ciclo_id)))


@coordenador_required
@require_POST
def ativar_perseverante(request, perseverante_id):
    try:
        participante = services.buscar_perseverante(perseverante_id)
    except Perseverante.DoesNotExist:
        raise Http404("Perseverante não encontrado.")
    try:
        services.ativar_perseverante(perseverante_id)
    except ValidationError as erro:
        messages.error(request, erro.message)
    else:
        messages.success(request, f"Perseverante “{participante}” ativado.")
    return redirect(_proximo(request, _url_perseverantes(participante.ciclo_id)))


@coordenador_required
@require_POST
def inativar_perseverantes(request):
    _em_lote(
        request,
        services.inativar_perseverante,
        Perseverante.DoesNotExist,
        lambda n: f"{_contagem(n, 'perseverante inativado', 'perseverantes inativados')}.",
    )
    return redirect(_proximo(request, reverse("cadastros:perseverantes")))


@coordenador_required
@require_POST
def excluir_perseverante(request, perseverante_id):
    try:
        participante = services.excluir_perseverante(perseverante_id)
    except Perseverante.DoesNotExist:
        raise Http404("Perseverante não encontrado.")
    messages.success(request, "Perseverante excluído a pedido.")
    return redirect(_proximo(request, _url_perseverantes(participante.ciclo_id)))


# ---------- Nomes para GP ----------

COLUNAS_INDICADOS = {
    "nome": lambda indicado: indicado.nome,
    **{campo: (lambda indicado, campo=campo: getattr(indicado, campo)) for campo, _ in ENCONTROS},
    "observacoes": lambda indicado: indicado.observacoes,
}


def _url_indicados(consulta=""):
    # Só a query string volta: o destino é sempre esta tela, então não há redirecionamento aberto.
    url = reverse("cadastros:indicados")
    return f"{url}?{consulta}" if consulta else url


# Qualquer perfil logado consulta e adiciona; editar e excluir ficam com o coordenador.
def indicados(request):
    filtro = IndicadoFiltroForm(request.GET or None)
    busca = encontro = ""
    if filtro.is_bound and filtro.is_valid():
        busca, encontro = filtro.cleaned_data["busca"], filtro.cleaned_data["encontro"]

    form = IndicadoForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            indicado = services.cadastrar_indicado(**form.cleaned_data)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, f"“{indicado}” adicionado aos nomes para GP.")
            return redirect(_url_indicados(request.GET.urlencode()))

    lista, ordem = ordenar(
        services.listar_indicados(busca, encontro), request.GET.get("ordem"), COLUNAS_INDICADOS, padrao="nome"
    )
    return render(
        request,
        "cadastros/indicados.html",
        {
            "form": form,
            "filtro": filtro,
            "filtrando": bool(busca or encontro),
            "indicados": lista,
            "ordem_aplicada": ordem,
            "encontros": ENCONTROS,
            "consulta": request.GET.urlencode(),
            # Limpar o filtro mantém a ordenação escolhida.
            "url_limpar": _url_indicados(urlencode({"ordem": request.GET["ordem"]}) if request.GET.get("ordem") else ""),
        },
    )


@coordenador_required
@require_POST
def editar_indicado(request, indicado_id):
    # Com JS a linha salva sozinha (autosalvar.js) e quer só um JSON; sem JS, o "Salvar" volta para a tela.
    automatico = request.headers.get("X-Autosalvar") == "1"
    consulta = request.POST.get("consulta", "")
    form = IndicadoForm(request.POST)
    erro = None
    if not form.is_valid():
        erro = "O nome não pode ficar em branco." if "nome" in form.errors else "O WhatsApp tem no máximo 20 caracteres."
    else:
        try:
            indicado = services.editar_indicado(indicado_id, **form.cleaned_data)
        except Indicado.DoesNotExist:
            raise Http404("Nome não encontrado.")
        except ValidationError as falha:
            erro = "; ".join(falha.messages)
    if automatico:
        return JsonResponse({"ok": erro is None, "erro": erro}, status=200 if erro is None else 400)
    if erro:
        messages.error(request, erro)
    else:
        messages.success(request, f"“{indicado}” atualizado.")
    return redirect(_url_indicados(consulta))


@coordenador_required
@require_POST
def tornar_perseverante(request, indicado_id):
    try:
        perseverante = services.tornar_perseverante(indicado_id, timezone.localdate())
    except Indicado.DoesNotExist:
        raise Http404("Nome não encontrado.")
    except ValidationError as erro:
        messages.error(request, "; ".join(erro.messages))
    else:
        messages.success(request, f"“{perseverante}” agora é perseverante da turma “{perseverante.ciclo}”.")
    return redirect(_url_indicados(request.POST.get("consulta", "")))


@coordenador_required
@require_POST
def excluir_indicado(request, indicado_id):
    try:
        indicado = services.excluir_indicado(indicado_id)
    except Indicado.DoesNotExist:
        raise Http404("Nome não encontrado.")
    messages.success(request, f"“{indicado}” removido dos nomes para GP.")
    return redirect(_url_indicados(request.POST.get("consulta", "")))


@coordenador_required
@require_POST
def excluir_indicados(request):
    _em_lote(
        request,
        services.excluir_indicado,
        Indicado.DoesNotExist,
        lambda n: f"{_contagem(n, 'nome removido', 'nomes removidos')} dos nomes para GP.",
    )
    return redirect(_proximo(request, reverse("cadastros:indicados")))

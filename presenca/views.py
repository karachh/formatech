from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone

from acesso.decorators import coordenador_required
from core.ordenacao import ordenar
from cadastros import services as cadastros
from cronograma.models import Formacao
from responsabilidades import services as responsabilidades

from . import services
from .forms import PresencaForm


@coordenador_required
def lancar_presenca(request, formacao_id):
    try:
        formacao = services.buscar_formacao(formacao_id)
    except Formacao.DoesNotExist:
        raise Http404("Formação não encontrada.")

    try:
        grade = services.grade_de_presenca(formacao)
    except ValidationError as erro:
        grade = []
        messages.error(request, " ".join(erro.messages))

    form = PresencaForm(request.POST or None, grade=grade)
    if request.method == "POST" and grade and form.is_valid():
        situacoes = form.situacoes()
        try:
            services.lancar_presencas(formacao_id, situacoes)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            resumo = services.resumo_da_presenca(situacoes.values())
            messages.success(request, f"Presença da formação de {formacao.data:%d/%m/%Y} gravada: {resumo}.")
            # Volta para a própria tela: reabrir mostra o que foi salvo.
            return redirect("presenca:lancar_presenca", formacao_id=formacao.pk)
    return render(
        request,
        "presenca/lancar_presenca.html",
        {
            "form": form,
            "formacao": formacao,
            # Texto sem JS: o que a tela abre marcado. O presenca.js atualiza a cada clique.
            "resumo": services.resumo_da_presenca(situacao for _, situacao in grade),
        },
    )


def frequencia(request):
    """Consulta: aberta aos dois perfis (o login já é exigido pelo middleware)."""
    ciclos = services.listar_ciclos()
    # Sem escolha, a turma em andamento (ou a próxima aberta); sem nenhuma das duas, a primeira da lista.
    atual = services.buscar_ciclo_padrao(timezone.localdate())
    padrao = atual.pk if atual else (ciclos[0].pk if ciclos else 0)
    try:
        ciclo_id = int(request.GET.get("ciclo") or padrao)
    except ValueError:
        raise Http404("Turma inválida.")
    linhas = []
    if ciclo_id:
        linhas, _ = services.frequencia_da_turma(services.listar_perseverantes_do_ciclo(ciclo_id))
    total_turma = len(linhas)
    linhas, escolha, tem_meus = _filtrar_por_responsavel(request, linhas, ciclo_id)
    linhas, ordem = ordenar(linhas, request.GET.get("ordem"), COLUNAS_FREQUENCIA)
    return render(
        request,
        "presenca/frequencia.html",
        {
            "ciclos": ciclos,
            "ciclo_id": ciclo_id,
            "linhas": linhas,
            "ordem_aplicada": ordem,
            "responsavel": escolha,
            "tem_meus": tem_meus,
            "total_turma": total_turma,
            "url_ver_todos": f"?ciclo={ciclo_id}&responsavel=todos",
        },
    )


def _filtrar_por_responsavel(request, linhas, ciclo_id):
    """Põe o responsável em cada linha (uma consulta) e aplica ?responsavel=meus|sem|todos.

    No perfil do formador, sem escolha na URL vale "meus"; "todos" é a opção de ver todos.
    O cálculo da frequência não muda: só quais linhas aparecem.
    """
    responsaveis = responsabilidades.responsaveis_dos_perseverantes(ciclo_id) if ciclo_id else {}
    meu_formador = cadastros.buscar_formador_do_usuario(request.user.pk)
    escolha = request.GET.get("responsavel")
    if escolha is None:
        escolha = "meus" if meu_formador else "todos"
    if escolha == "meus" and meu_formador is None:
        escolha = "todos"
    com_responsavel = [(p, f, responsaveis.get(p.pk)) for p, f in linhas]
    if escolha == "sem":
        com_responsavel = [l for l in com_responsavel if l[2] is None]
    elif escolha == "meus":
        com_responsavel = [l for l in com_responsavel if l[2] == meu_formador]
    return com_responsavel, escolha, meu_formador is not None


COLUNAS_FREQUENCIA = {
    "perseverante": lambda linha: linha[0].nome,
    "presente": lambda linha: linha[1]["presente"],
    "ausente": lambda linha: linha[1]["ausente"],
    "justificado": lambda linha: linha[1]["justificado"],
    "responsavel": lambda linha: linha[2].nome if linha[2] else None,
}

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import redirect, render

from acesso.decorators import coordenador_required
from core.ordenacao import ordenar
from cronograma.models import Formacao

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
    try:
        ciclo_id = int(request.GET.get("ciclo") or (ciclos[0].pk if ciclos else 0))
    except ValueError:
        raise Http404("Turma inválida.")
    linhas = []
    if ciclo_id:
        linhas, _ = services.frequencia_da_turma(services.listar_perseverantes_do_ciclo(ciclo_id))
    linhas, ordem = ordenar(linhas, request.GET.get("ordem"), COLUNAS_FREQUENCIA)
    return render(
        request,
        "presenca/frequencia.html",
        {"ciclos": ciclos, "ciclo_id": ciclo_id, "linhas": linhas, "ordem_aplicada": ordem},
    )


COLUNAS_FREQUENCIA = {
    "perseverante": lambda linha: linha[0].nome,
    "presente": lambda linha: linha[1]["presente"],
    "ausente": lambda linha: linha[1]["ausente"],
    "justificado": lambda linha: linha[1]["justificado"],
}

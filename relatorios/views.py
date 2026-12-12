from django.core.exceptions import ValidationError
from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import render
from django.utils import timezone

from acesso.decorators import coordenador_required
from acesso.models import Usuario
from cadastros.models import Ciclo

from . import services
from .exportacao import gerar_pdf, gerar_planilha, nome_arquivo_relatorio
from .forms import CicloRelatorioForm

TIPO_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _relatorio_do_formulario(form):
    """O relatório do ciclo escolhido, ou None com o erro anotado no form."""
    try:
        return services.consolidar_relatorio(form.cleaned_data["ciclo"])
    except ValidationError as erro:
        form.add_error("ciclo", erro)
        return None


@coordenador_required
def fechamento(request):
    ciclos = services.listar_ciclos_encerrados()
    form = CicloRelatorioForm(request.GET or None, ciclos=ciclos)
    relatorio = None
    if form.is_valid() and form.cleaned_data["ciclo"]:
        relatorio = _relatorio_do_formulario(form)
    return render(
        request,
        "relatorios/fechamento.html",
        {"ciclos": ciclos, "form": form, "relatorio": relatorio},
    )


def _baixar(request, gerar, tipo, extensao):
    form = CicloRelatorioForm(request.GET or None, ciclos=services.listar_ciclos_encerrados())
    relatorio = None
    if form.is_valid():
        if form.cleaned_data["ciclo"]:
            relatorio = _relatorio_do_formulario(form)
        else:
            form.add_error("ciclo", "Selecione uma turma encerrada.")
    if relatorio is None:
        return HttpResponseBadRequest("; ".join(form.errors.get("ciclo", [])))

    resposta = HttpResponse(gerar(relatorio), content_type=tipo)
    resposta["Content-Disposition"] = (
        f'attachment; filename="{nome_arquivo_relatorio(relatorio["ciclo"], extensao)}"'
    )
    return resposta


@coordenador_required
def excel(request):
    return _baixar(request, gerar_planilha, TIPO_XLSX, "xlsx")


@coordenador_required
def pdf(request):
    return _baixar(request, gerar_pdf, "application/pdf", "pdf")


def listas(request):
    """Listas por regra da turma escolhida (padrão: a turma de hoje).

    O coordenador vê todas; o formador, só as de perseverantes, com "só os meus" (?meus=1|0).
    """
    try:
        ciclo = services.ciclo_das_listas(request.GET.get("ciclo"), timezone.localdate())
    except (Ciclo.DoesNotExist, ValueError):
        raise Http404("Turma inválida.")
    eh_coordenador = request.user.perfil == Usuario.Perfil.COORDENADOR
    formador = services.formador_do_usuario(request.user.pk)
    padrao = "0" if eh_coordenador else "1"
    so_meus = formador is not None and request.GET.get("meus", padrao) == "1"
    listas = []
    if ciclo:
        listas = services.listas_da_turma(
            ciclo,
            chaves=None if eh_coordenador else services.LISTAS_DO_FORMADOR,
            formador_id=formador.pk if so_meus else None,
        )
    return render(
        request,
        "relatorios/listas.html",
        {
            "ciclos": services.listar_ciclos(),
            "ciclo": ciclo,
            "listas": listas,
            "formador": formador,
            "so_meus": so_meus,
            "eh_coordenador": eh_coordenador,
        },
    )

from django.db import transaction
from django.db.models import Count, ProtectedError, Q

from cadastros.models import Formador, Tema

from .models import Compromisso, Formacao, TrocaFormador


def listar_formacoes_do_ciclo(ciclo):
    """RN002: pertencem ao ciclo as formações com data entre o início e o fim, inclusive."""
    return list(
        Formacao.objects.filter(data__range=(ciclo.inicio, ciclo.fim))
        .select_related("tema", "formador")
        .order_by("data", "id")
    )


def buscar_formacao(formacao_id):
    return Formacao.objects.select_related("tema", "formador").get(pk=formacao_id)


def salvar_formacao(formacao):
    formacao.save()
    return formacao


class FormacaoComPresencas(Exception):
    pass


def excluir_formacao(formacao):
    # As trocas só descrevem esta formação e saem junto; a presença tem PROTECT e barra a exclusão.
    try:
        with transaction.atomic():
            TrocaFormador.objects.filter(formacao=formacao).delete()
            formacao.delete()
    except ProtectedError as erro:
        raise FormacaoComPresencas from erro


def _formacoes_realizadas():
    return Formacao.objects.filter(situacao=Formacao.Situacao.REALIZADA)


def listar_temas_ministrados_por_formador(formador_id):
    return list(
        _formacoes_realizadas()
        .filter(formador_id=formador_id, tema__isnull=False)
        .values_list("tema__nome", flat=True)
        .distinct()
        .order_by("tema__nome")
    )


def listar_historico_temas_por_formador(formador_id):
    return list(
        _formacoes_realizadas()
        .filter(formador_id=formador_id, tema__isnull=False)
        .select_related("tema")
        .order_by("-data", "-pk")
    )


def listar_historicos_de_temas(formador_ids):
    """{formador_id: realizadas com tema, da mais recente para a mais antiga}, numa consulta só."""
    historicos = {}
    realizadas = (
        _formacoes_realizadas()
        .filter(formador_id__in=formador_ids, tema__isnull=False)
        .select_related("tema")
        .order_by("-data", "-pk")
    )
    for formacao in realizadas:
        historicos.setdefault(formacao.formador_id, []).append(formacao)
    return historicos


def buscar_formacao_para_alterar(formacao_id):
    """Trava a linha até o fim da transação (usar dentro de transaction.atomic())."""
    return (
        Formacao.objects.select_for_update(of=("self",))
        .select_related("tema", "formador")
        .get(pk=formacao_id)
    )


def buscar_formador_ativo(formador_id):
    return Formador.objects.filter(pk=formador_id, ativo=True).first()


def listar_formacoes_para_alterar(formacao_ids):
    return list(Formacao.objects.select_for_update().filter(pk__in=formacao_ids).order_by("pk"))


def listar_historico_formadores_por_tema(tema_id):
    return list(
        _formacoes_realizadas()
        .filter(tema_id=tema_id, formador__isnull=False)
        .select_related("formador")
        .order_by("-data", "-pk")
    )


def contar_formacoes_do_formador_no_ciclo(formador_id, ciclo):
    return (
        Formacao.objects.filter(
            formador_id=formador_id,
            data__range=(ciclo.inicio, ciclo.fim),
        )
        .exclude(situacao=Formacao.Situacao.CANCELADA)
        .count()
    )


def listar_temas_da_apostila():
    return list(Tema.objects.filter(tipo=Tema.Tipo.APOSTILA).order_by("rotulo", "nome"))


def listar_formacoes_com_tema_do_ciclo(ciclo):
    return list(
        Formacao.objects.filter(data__range=(ciclo.inicio, ciclo.fim), tema__isnull=False)
        .select_related("tema")
        .order_by("data", "id")
    )


def listar_formacoes_do_mes(ano, mes):
    """Formações do mês, sem as canceladas."""
    return list(
        Formacao.objects.filter(data__year=ano, data__month=mes)
        .exclude(situacao=Formacao.Situacao.CANCELADA)
        .select_related("tema", "formador")
        .order_by("data", "id")
    )


def contar_formacoes_por_formador(ciclo):
    linhas = (
        Formacao.objects.filter(
            data__range=(ciclo.inicio, ciclo.fim),
            situacao=Formacao.Situacao.REALIZADA,
            formador__isnull=False,
        )
        .values("formador_id")
        .annotate(total=Count("id"))
    )
    return {linha["formador_id"]: linha["total"] for linha in linhas}


def trocar_formador_da_formacao(formacao, formador_novo, data):
    with transaction.atomic():
        TrocaFormador.objects.create(
            formacao=formacao,
            formador_anterior=formacao.formador,
            formador_novo=formador_novo,
            data=data,
        )
        formacao.formador = formador_novo
        formacao.save()
    return formacao


def listar_trocas_da_formacao(formacao_id):
    return list(
        TrocaFormador.objects.filter(formacao_id=formacao_id)
        .select_related("formador_anterior", "formador_novo")
        .order_by("data", "id")
    )


def contar_formacoes_do_ciclo(ciclo):
    return Formacao.objects.filter(data__range=(ciclo.inicio, ciclo.fim)).count()


def contar_trocas_do_ciclo(ciclo):
    return TrocaFormador.objects.filter(formacao__data__range=(ciclo.inicio, ciclo.fim)).count()


def listar_formacoes_entre(inicio, fim):
    """Todas as formações no intervalo, inclusive as canceladas (o calendário mostra todas)."""
    return list(
        Formacao.objects.filter(data__range=(inicio, fim))
        .select_related("tema", "formador")
        .order_by("data", "id")
    )


def listar_proximas_previstas(hoje, limite):
    return list(
        Formacao.objects.filter(data__gte=hoje, situacao=Formacao.Situacao.PREVISTA)
        .select_related("tema", "formador")
        .order_by("data", "id")[:limite]
    )


def listar_formacoes_sem_data():
    return list(Formacao.objects.filter(data__isnull=True).select_related("tema", "formador").order_by("id"))


def buscar_compromisso(compromisso_id):
    return Compromisso.objects.get(pk=compromisso_id)


def salvar_compromisso(compromisso):
    compromisso.save()
    return compromisso


def excluir_compromisso(compromisso):
    compromisso.delete()


def listar_compromissos_entre(inicio, fim):
    """Os que cruzam o intervalo: começam até o fim dele e terminam (fim, ou o próprio início) depois do começo."""
    termina_depois = Q(fim__gte=inicio) | Q(fim__isnull=True, inicio__gte=inicio)
    return list(
        Compromisso.objects.filter(termina_depois, inicio__lte=fim).order_by("inicio", "horario", "id")
    )


def listar_compromissos_sem_data():
    return list(Compromisso.objects.filter(inicio__isnull=True).order_by("id"))

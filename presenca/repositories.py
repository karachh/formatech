from django.db import transaction
from django.db.models import Count, F

from cronograma.models import Formacao

from .models import Presenca


def situacoes_da_formacao(formacao_id):
    """{perseverante_id: situacao} do que já foi lançado na formação."""
    return dict(
        Presenca.objects.filter(formacao_id=formacao_id).values_list("perseverante_id", "situacao")
    )


def salvar_presencas(formacao_id, situacoes):
    # NFR001: se uma linha falhar, o atomic() desfaz todas as outras.
    # Um INSERT só: cria na primeira vez; na reabertura, o ON CONFLICT corrige a linha existente.
    with transaction.atomic():
        Presenca.objects.bulk_create(
            [
                Presenca(formacao_id=formacao_id, perseverante_id=perseverante_id, situacao=situacao)
                for perseverante_id, situacao in situacoes.items()
            ],
            update_conflicts=True,
            unique_fields=["formacao", "perseverante"],
            update_fields=["situacao", "atualizado_em"],
        )


def contar_presencas_por_perseverante(perseverante_ids):
    """{perseverante_id: {situacao: total}} numa consulta só, cada um dentro das datas da própria turma."""
    contagens = {pk: dict.fromkeys(Presenca.Situacao.values, 0) for pk in perseverante_ids}
    linhas = (
        Presenca.objects.filter(
            perseverante_id__in=perseverante_ids,
            formacao__data__gte=F("perseverante__ciclo__inicio"),
            formacao__data__lte=F("perseverante__ciclo__fim"),
        )
        .exclude(formacao__situacao=Formacao.Situacao.CANCELADA)
        .values("perseverante_id", "situacao")
        .annotate(total=Count("id"))
    )
    for linha in linhas:
        contagens[linha["perseverante_id"]][linha["situacao"]] = linha["total"]
    return contagens


def formacoes_com_presenca(formacao_ids):
    """Dos ids informados, os que já têm alguma presença lançada."""
    return set(
        Presenca.objects.filter(formacao_id__in=formacao_ids)
        .values_list("formacao_id", flat=True)
        .distinct()
    )


def situacoes_das_formacoes(formacao_ids):
    """{(perseverante_id, formacao_id): situacao} de tudo o que foi lançado nessas formações."""
    return {
        (perseverante_id, formacao_id): situacao
        for perseverante_id, formacao_id, situacao in Presenca.objects.filter(
            formacao_id__in=formacao_ids
        ).values_list("perseverante_id", "formacao_id", "situacao")
    }

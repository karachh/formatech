from django.db import transaction
from django.db.models import Count

from cronograma.models import Formacao

from .models import Presenca


def situacoes_da_formacao(formacao_id):
    """{perseverante_id: situacao} do que já foi lançado na formação."""
    return dict(
        Presenca.objects.filter(formacao_id=formacao_id).values_list("perseverante_id", "situacao")
    )


def salvar_presencas(formacao_id, situacoes):
    # NFR001: se uma linha falhar, o atomic() desfaz todas as outras.
    with transaction.atomic():
        for perseverante_id, situacao in situacoes.items():
            # Cria na primeira vez; na reabertura, corrige a linha existente.
            Presenca.objects.update_or_create(
                formacao_id=formacao_id,
                perseverante_id=perseverante_id,
                defaults={"situacao": situacao},
            )


def contar_presencas_por_situacao(perseverante, ciclo):
    linhas = (
        Presenca.objects.filter(
            perseverante=perseverante,
            formacao__data__range=(ciclo.inicio, ciclo.fim),
        )
        .exclude(formacao__situacao=Formacao.Situacao.CANCELADA)
        .values("situacao")
        .annotate(total=Count("id"))
    )
    contagem = dict.fromkeys(Presenca.Situacao.values, 0)
    for linha in linhas:
        contagem[linha["situacao"]] = linha["total"]
    return contagem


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

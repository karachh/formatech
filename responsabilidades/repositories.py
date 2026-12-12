from django.db import IntegrityError, transaction
from django.utils import timezone

from core.repositories import salvar

from .models import Acompanhamento, AtribuicaoFrente, Frente


class NomeDeFrenteEmUso(Exception):
    """O banco recusou a frente pela UNIQUE frente_nome_unico."""


class MudancaSimultanea(Exception):
    """O banco recusou pela UNIQUE acompanhamento_aberto_unico (RN009) ou atribuicao_frente_unica:
    outra gravação mexeu nos mesmos registros ao mesmo tempo."""


class FimAntesDoInicio(Exception):
    """O banco recusou pelo CHECK acompanhamento_fim_depois_inicio."""


_EXCECOES = {
    "acompanhamento_aberto_unico": MudancaSimultanea,
    "atribuicao_frente_unica": MudancaSimultanea,
    "acompanhamento_fim_depois_inicio": FimAntesDoInicio,
}


def _gravar(funcao):
    """Roda `funcao` num savepoint e troca as violações conhecidas pelas exceções acima."""
    try:
        with transaction.atomic():
            return funcao()
    except IntegrityError as erro:
        restricao = getattr(getattr(erro.__cause__, "diag", None), "constraint_name", None)
        if restricao in _EXCECOES:
            raise _EXCECOES[restricao] from erro
        raise


# ---------- Frentes ----------


def listar_frentes(incluir_inativas=False):
    consulta = Frente.objects.all() if incluir_inativas else Frente.objects.filter(ativa=True)
    return list(consulta.order_by("nome"))


def buscar_frente(frente_id):
    """Levanta Frente.DoesNotExist se o id não existir."""
    return Frente.objects.get(pk=frente_id)


def existe_frente(nome):
    return Frente.objects.filter(nome__iexact=nome).exists()


def salvar_frente(frente):
    return salvar(frente, "frente_nome_unico", NomeDeFrenteEmUso)


def listar_frentes_ativas_por_ids(frente_ids):
    return list(Frente.objects.filter(pk__in=frente_ids, ativa=True))


# ---------- Frentes de cada formador ----------


def _atribuicoes_ativas(ciclo_id):
    return AtribuicaoFrente.objects.filter(ciclo_id=ciclo_id, frente__ativa=True)


def ids_de_frentes_do_formador(formador_id, ciclo_id):
    """Só as frentes ativas: as inativas ficam guardadas, sem aparecer nem ser trocadas."""
    return list(_atribuicoes_ativas(ciclo_id).filter(formador_id=formador_id).values_list("frente_id", flat=True))


def trocar_frentes_do_formador(formador_id, ciclo_id, incluir, excluir):
    def gravar():
        AtribuicaoFrente.objects.filter(formador_id=formador_id, ciclo_id=ciclo_id, frente_id__in=excluir).delete()
        AtribuicaoFrente.objects.bulk_create(
            AtribuicaoFrente(formador_id=formador_id, ciclo_id=ciclo_id, frente_id=frente_id) for frente_id in incluir
        )

    _gravar(gravar)


def frentes_do_formador(formador_id, ciclo_id):
    atribuicoes = _atribuicoes_ativas(ciclo_id).filter(formador_id=formador_id).select_related("frente")
    return [a.frente for a in atribuicoes.order_by("frente__nome")]


def formadores_da_frente(frente_id, ciclo_id):
    atribuicoes = AtribuicaoFrente.objects.filter(frente_id=frente_id, ciclo_id=ciclo_id).select_related("formador")
    return [a.formador for a in atribuicoes.order_by("formador__nome")]


def frentes_por_formador(ciclo_id):
    """{formador_id: [Frente ativa]} numa consulta só."""
    agrupado = {}
    for atribuicao in _atribuicoes_ativas(ciclo_id).select_related("frente").order_by("frente__nome"):
        agrupado.setdefault(atribuicao.formador_id, []).append(atribuicao.frente)
    return agrupado


# ---------- Acompanhamento ----------


def _abertos():
    return Acompanhamento.objects.filter(fim__isnull=True)


def responsaveis_abertos(perseverante_ids):
    """{perseverante_id: formador_id} de quem tem acompanhamento aberto."""
    return dict(_abertos().filter(perseverante_id__in=perseverante_ids).values_list("perseverante_id", "formador_id"))


def mudar_responsaveis(fechar, abrir, data):
    """Fecha os abertos de `fechar` com fim=data e abre um para cada (perseverante_id, formador_id)."""

    def gravar():
        # update() não aciona o auto_now: o atualizado_em vai junto (RN008).
        _abertos().filter(perseverante_id__in=fechar).update(fim=data, atualizado_em=timezone.now())
        Acompanhamento.objects.bulk_create(
            Acompanhamento(perseverante_id=perseverante_id, formador_id=formador_id, inicio=data)
            for perseverante_id, formador_id in abrir
        )

    _gravar(gravar)


def buscar_responsavel(perseverante_id):
    aberto = _abertos().filter(perseverante_id=perseverante_id).select_related("formador").first()
    return aberto.formador if aberto else None


def responsaveis_do_ciclo(ciclo_id):
    """{perseverante_id: Formador} dos acompanhamentos abertos da turma, numa consulta só."""
    abertos = _abertos().filter(perseverante__ciclo_id=ciclo_id).select_related("formador")
    return {a.perseverante_id: a.formador for a in abertos}


def perseverantes_do_formador(formador_id, ciclo_id):
    abertos = _abertos().filter(
        formador_id=formador_id, perseverante__ciclo_id=ciclo_id, perseverante__ativo=True
    ).select_related("perseverante")
    return [a.perseverante for a in abertos.order_by("perseverante__nome")]


def historico_do_perseverante(perseverante_id):
    consulta = Acompanhamento.objects.filter(perseverante_id=perseverante_id).select_related("formador")
    return list(consulta.order_by("-inicio", "-id"))

"""Selos do seletor de formador: o que a escolha geraria, mostrado ANTES de escolher (RN001).

Função pura (NFM001): recebe listas e dicionários já buscados pelo serviço e não toca
o banco. Não reescreve regra: roda `avisos.verificar_avisos` e `avisos.encontrar_buracos`
uma vez para cada formador, como se ele já estivesse escalado.
"""

import copy
from dataclasses import dataclass

from . import avisos

ROTULOS = {
    avisos.FormadorJaMinistrouTema.codigo: "já deu este tema",
    avisos.FORMADOR_SEGUIDO: "duas formações seguidas",
}


@dataclass(frozen=True)
class Selo:
    codigo: str
    rotulo: str
    mensagem: str


@dataclass(frozen=True)
class SeloDoFormador:
    formador: object
    selos: list
    carga: int
    ultima_vez: object  # data da última vez que deu este tema; None se nunca deu
    tem_tema: bool  # sem tema na formação, "última vez" não se aplica


def _seguidos(formacoes):
    return {b.formacao.pk for b in avisos.encontrar_buracos(formacoes, []) if b.codigo == avisos.FORMADOR_SEGUIDO}


def _com_formador(formacao, formador):
    copia = copy.copy(formacao)
    copia.formador, copia.formador_id = formador, formador.pk
    return copia


def montar_selos(formacao, formadores, formacoes_da_turma, historicos):
    """Um SeloDoFormador por formador, na ordem recebida.

    formacao: a que está sendo escalada ou trocada.
    formacoes_da_turma: todas as da turma, em ordem de data (inclui `formacao`).
    historicos: {formador_id: formações realizadas dele, da mais recente para a mais antiga}.
    """
    carga = {}
    for outra in formacoes_da_turma:
        if outra.formador_id is not None and outra.situacao != "cancelada":
            carga[outra.formador_id] = carga.get(outra.formador_id, 0) + 1
    ja_seguidos = _seguidos(formacoes_da_turma)

    resultado = []
    for formador in formadores:
        historico = historicos.get(formador.pk, [])
        simulada = _com_formador(formacao, formador)
        selos = [Selo(a.codigo, ROTULOS.get(a.codigo, a.codigo), a.mensagem)
                 for a in avisos.verificar_avisos(simulada, formador, historico)]

        # Só o que a escolha criaria: pares seguidos que já existem na turma não contam.
        turma = [simulada if f.pk == formacao.pk else f for f in formacoes_da_turma]
        novos = _seguidos(turma) - ja_seguidos
        for b in avisos.encontrar_buracos(turma, []):
            if b.codigo == avisos.FORMADOR_SEGUIDO and b.formacao.pk in novos and b.formacao.formador_id == formador.pk:
                selos.append(Selo(b.codigo, ROTULOS[b.codigo], b.mensagem))

        ultima = next((h.data for h in historico if formacao.tema_id and h.tema_id == formacao.tema_id), None)
        resultado.append(SeloDoFormador(formador, selos, carga.get(formador.pk, 0), ultima, formacao.tema_id is not None))
    return resultado

from django.core.exceptions import ValidationError

from cadastros import services as cadastros
from cadastros.models import Ciclo
from cronograma import services as cronograma
from cronograma.models import Formacao
from presenca import services as presenca


def listar_ciclos_encerrados():
    return [
        ciclo
        for ciclo in cadastros.listar_ciclos()
        if ciclo.situacao == Ciclo.Situacao.ENCERRADO
    ]


def consolidar_relatorio(ciclo_id):
    try:
        ciclo = cadastros.buscar_ciclo(ciclo_id)
    except (Ciclo.DoesNotExist, TypeError, ValueError):
        raise ValidationError({"ciclo": "Selecione um ciclo válido."})

    if ciclo.situacao != Ciclo.Situacao.ENCERRADO:
        raise ValidationError({"ciclo": "O relatório só pode ser gerado para um ciclo encerrado."})

    formacoes = cronograma.listar_formacoes_do_ciclo(ciclo)
    cobertura = cronograma.classificar_cobertura(ciclo)
    formadores = cronograma.carga_por_formador(ciclo)

    frequencias = []
    totais_frequencia = {"presente": 0, "ausente": 0, "justificado": 0}
    for perseverante in cadastros.listar_perseverantes(ciclo.pk):
        contagem = presenca.frequencia_do_perseverante(perseverante)
        frequencias.append((perseverante, contagem))
        for situacao, total in contagem.items():
            totais_frequencia[situacao] += total

    return {
        "ciclo": ciclo,
        "realizadas": [
            formacao
            for formacao in formacoes
            if formacao.situacao == Formacao.Situacao.REALIZADA
        ],
        "canceladas": [
            formacao
            for formacao in formacoes
            if formacao.situacao == Formacao.Situacao.CANCELADA
        ],
        "cobertura": cobertura,
        "total_temas": sum(len(temas) for temas in cobertura.values()),
        "carga": formadores,
        "trocas": cronograma.numero_de_trocas_do_ciclo(ciclo),
        "frequencias": frequencias,
        "totais_frequencia": totais_frequencia,
    }


def painel_do_coordenador(hoje):
    """O que a tela inicial do coordenador mostra sobre o ciclo de hoje (tudo calculado, RN006)."""
    ciclo = cadastros.buscar_ciclo_da_data(hoje)
    if ciclo is None:
        return {"ciclo": None}

    formacoes = cronograma.listar_formacoes_do_ciclo(ciclo)
    previstas = [f for f in formacoes if f.situacao == Formacao.Situacao.PREVISTA and f.data >= hoje]
    realizadas = [f for f in formacoes if f.situacao == Formacao.Situacao.REALIZADA]
    proxima = previstas[0] if previstas else None

    frequencia = {"presente": 0, "ausente": 0, "justificado": 0}
    perseverantes = cadastros.listar_perseverantes_ativos(ciclo.pk)
    for perseverante in perseverantes:
        for situacao, total in presenca.frequencia_do_perseverante(perseverante).items():
            frequencia[situacao] += total
    lancadas = sum(frequencia.values())

    carga = cronograma.carga_por_formador(ciclo)
    return {
        "ciclo": ciclo,
        "proxima": proxima,
        "dias_ate_proxima": (proxima.data - hoje).days if proxima else None,
        "avisos_proxima": cronograma.avisos_da_formacao(proxima) if proxima else [],
        "sem_formador": [f for f in previstas if f.formador_id is None],
        "sem_presenca": presenca.formacoes_sem_presenca(realizadas),
        "agenda": previstas[:6],
        "trilha": cronograma.trilha_da_apostila(ciclo),
        "carga": carga,
        "maior_carga": max((total for _, total in carga), default=0),
        "frequencia": frequencia,
        "presenca_media": round(100 * frequencia["presente"] / lancadas) if lancadas else None,
        "perseverantes_ativos": len(perseverantes),
    }


def painel_do_formador(usuario_id, hoje):
    """A tela inicial do formador: as próximas datas dele e as do ciclo."""
    formador = cronograma.formador_do_usuario(usuario_id)
    ciclo = cadastros.buscar_ciclo_da_data(hoje)
    if formador is None or ciclo is None:
        return {"formador": formador, "ciclo": ciclo}

    formacoes = cronograma.listar_formacoes_do_ciclo(ciclo)
    previstas = [f for f in formacoes if f.situacao == Formacao.Situacao.PREVISTA and f.data >= hoje]
    minhas = cronograma.datas_do_formador(formador, previstas)
    return {
        "formador": formador,
        "ciclo": ciclo,
        "minha_proxima": minhas[0] if minhas else None,
        "minhas": minhas,
        "agenda": previstas[:6],
    }

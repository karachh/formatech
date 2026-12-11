from django.core.exceptions import ValidationError

from cadastros import services as cadastros
from cadastros.models import Ciclo
from cronograma import services as cronograma
from cronograma.models import Formacao
from presenca import services as presenca


def listar_ciclos():
    return cadastros.listar_ciclos()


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

    frequencias, totais_frequencia = presenca.frequencia_da_turma(cadastros.listar_perseverantes(ciclo.pk))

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

    perseverantes = cadastros.listar_perseverantes_ativos(ciclo.pk)
    linhas_frequencia, frequencia = presenca.frequencia_da_turma(perseverantes)
    lancadas = sum(frequencia.values())

    carga = cronograma.carga_por_formador(ciclo)
    sem_formador = [f for f in previstas if f.formador_id is None]
    sem_presenca = presenca.formacoes_sem_presenca(realizadas)
    listas = _montar_listas(formacoes, perseverantes, linhas_frequencia, carga, sem_presenca)
    return {
        "ciclo": ciclo,
        "proxima": proxima,
        "dias_ate_proxima": (proxima.data - hoje).days if proxima else None,
        "avisos_proxima": cronograma.avisos_da_formacao(proxima) if proxima else [],
        "sem_formador": sem_formador,
        "sem_presenca": sem_presenca,
        # "Precisa de atenção": só as listas com alguém. A de formações sem presença
        # já aparece item a item (sem_presenca), então não entra de novo como contagem.
        "listas_com_itens": [
            lista for lista in listas if lista["itens"] and lista["chave"] != LISTA_SEM_PRESENCA
        ],
        "agenda": previstas[:6],
        "trilha": cronograma.trilha_da_apostila(ciclo),
        "carga": carga,
        "maior_carga": max((total for _, total in carga), default=0),
        "frequencia": frequencia,
        "presenca_media": round(100 * frequencia["presente"] / lancadas) if lancadas else None,
        "perseverantes_ativos": len(perseverantes),
    }


def painel_do_formador(usuario_id, hoje):
    """A tela inicial do formador: a próxima data dele, as do ciclo e as trocas que o envolvem."""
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
        "minhas_trocas": _trocas_do_formador(formador, previstas),
    }


def _trocas_do_formador(formador, formacoes):
    """[(formação, troca, entrou?)] das trocas destas formações em que o formador entrou ou saiu.

    RN007: a troca é um fato registrado; aqui só se lê o que já foi gravado.
    """
    trocas = []
    for formacao in formacoes:
        for troca in cronograma.trocas_da_formacao(formacao.pk):
            if formador.pk in (troca.formador_novo_id, troca.formador_anterior_id):
                trocas.append((formacao, troca, troca.formador_novo_id == formador.pk))
    return trocas


# ---------- Listas por regra (RN005/RN006: calculadas na hora, nada é guardado) ----------

LISTA_FALTAS_SEGUIDAS = "faltas-seguidas"
LISTA_FREQUENCIA_BAIXA = "frequencia-baixa"
LISTA_FORMADORES_SEM_FORMACAO = "formadores-sem-formacao"
LISTA_SEM_PRESENCA = "sem-presenca"


def ciclo_das_listas(ciclo_id, hoje):
    """A turma escolhida; sem escolha, a de hoje; sem turma hoje, a mais recente (ou None).

    Turma inexistente propaga Ciclo.DoesNotExist.
    """
    if ciclo_id:
        return cadastros.buscar_ciclo(ciclo_id)
    ciclo = cadastros.buscar_ciclo_da_data(hoje)
    if ciclo is None:
        ciclos = cadastros.listar_ciclos()
        ciclo = ciclos[0] if ciclos else None
    return ciclo


def listas_da_turma(ciclo):
    """As quatro listas fixas da turma, na ordem em que a tela mostra."""
    formacoes = cronograma.listar_formacoes_do_ciclo(ciclo)
    realizadas = [f for f in formacoes if f.situacao == Formacao.Situacao.REALIZADA]
    perseverantes = cadastros.listar_perseverantes_ativos(ciclo.pk)
    linhas_frequencia, _ = presenca.frequencia_da_turma(perseverantes)
    return _montar_listas(
        formacoes,
        perseverantes,
        linhas_frequencia,
        cronograma.carga_por_formador(ciclo),
        presenca.formacoes_sem_presenca(realizadas),
    )


def _montar_listas(formacoes, perseverantes, linhas_frequencia, carga, sem_presenca):
    realizadas = [f for f in formacoes if f.situacao == Formacao.Situacao.REALIZADA]
    previstas = [f for f in formacoes if f.situacao == Formacao.Situacao.PREVISTA]
    proxima_de = {}
    for formacao in previstas:
        if formacao.formador_id is not None:
            proxima_de.setdefault(formacao.formador_id, formacao)
    return [
        {
            "chave": LISTA_FALTAS_SEGUIDAS,
            "titulo": "Faltas seguidas",
            "regra": (
                f"Perseverantes ativos com {presenca.MINIMO_DE_FALTAS_SEGUIDAS} ou mais faltas não "
                "justificadas seguidas nas últimas formações realizadas; presença ou falta "
                "justificada interrompem a sequência."
            ),
            "itens": presenca.faltas_seguidas_da_turma(perseverantes, realizadas),
        },
        {
            "chave": LISTA_FREQUENCIA_BAIXA,
            "titulo": "Frequência baixa",
            "regra": (
                f"Perseverantes ativos com menos de {presenca.FREQUENCIA_MINIMA}% de presença "
                "entre as presenças já lançadas na turma."
            ),
            "itens": presenca.abaixo_da_frequencia(linhas_frequencia),
        },
        {
            "chave": LISTA_FORMADORES_SEM_FORMACAO,
            "titulo": "Formadores sem formação na turma",
            "regra": "Formadores ativos que ainda não deram nenhuma formação realizada nesta turma.",
            "itens": [(formador, proxima_de.get(formador.pk)) for formador, total in carga if total == 0],
        },
        {
            "chave": LISTA_SEM_PRESENCA,
            "titulo": "Formações sem presença",
            "regra": "Formações já realizadas nesta turma que ainda não têm presença lançada.",
            "itens": sem_presenca,
        },
    ]


def agenda_do_inicio(hoje, mes=None):
    """Calendário do mês e próximas formações: aparecem na tela inicial dos dois perfis."""
    return {
        "calendario": cronograma.calendario_do_mes(mes, hoje),
        "proximas": cronograma.proximas_formacoes(hoje),
    }

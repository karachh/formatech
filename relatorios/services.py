from django.core.exceptions import ValidationError
from django.utils import timezone

from cadastros import services as cadastros
from cadastros.models import Ciclo
from cronograma import services as cronograma
from cronograma.models import Formacao
from presenca import services as presenca
from responsabilidades import services as responsabilidades


def listar_ciclos():
    return cadastros.listar_ciclos()


def listar_ciclos_encerrados():
    return [
        ciclo
        for ciclo in cadastros.listar_ciclos()
        if ciclo.situacao == Ciclo.Situacao.ENCERRADO
    ]


def consolidar_relatorio(ciclo_id, hoje=None):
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
    distribuicao = responsabilidades.distribuicao_do_ciclo(ciclo.pk, hoje or timezone.localdate())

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
        "distribuicao": distribuicao,
        "responsaveis": linhas_de_responsaveis(distribuicao),
    }


def linhas_de_responsaveis(distribuicao):
    """[(nome do perseverante, nome do responsável ou "Sem responsável")], por nome. Sem banco (NFM001)."""
    linhas = [
        (perseverante.nome, linha["formador"].nome)
        for linha in distribuicao["formadores"]
        for perseverante in linha["perseverantes"]
    ]
    linhas += [(perseverante.nome, "Sem responsável") for perseverante in distribuicao["sem_responsavel"]]
    return sorted(linhas, key=lambda linha: linha[0].lower())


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
    responsaveis = responsabilidades.responsaveis_dos_perseverantes(ciclo.pk)
    listas = _montar_listas(formacoes, perseverantes, linhas_frequencia, carga, sem_presenca, responsaveis)
    distribuicao = responsabilidades.distribuicao_do_ciclo(ciclo.pk, hoje)
    return {
        "ciclo": ciclo,
        "proxima": proxima,
        "dias_ate_proxima": (proxima.data - hoje).days if proxima else None,
        "avisos_proxima": cronograma.avisos_da_formacao(proxima) if proxima else [],
        "sem_formador": sem_formador,
        "sem_presenca": sem_presenca,
        # "Precisa de atenção": só as listas com alguém. A de formações sem presença já aparece
        # item a item e a de sem responsável vem da distribuição (distribuicao_pendente).
        "listas_com_itens": [
            lista for lista in listas if lista["itens"] and lista["chave"] not in LISTAS_FORA_DA_ATENCAO
        ],
        "distribuicao_pendente": pendencias_da_distribuicao(
            distribuicao["sem_responsavel"], distribuicao["sem_frente"]
        ),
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
    realizadas = [f for f in formacoes if f.situacao == Formacao.Situacao.REALIZADA]
    meus = responsabilidades.perseverantes_do_formador(formador.pk, ciclo.pk)
    linhas_frequencia, _ = presenca.frequencia_da_turma(meus)
    faltas = {p.pk: total for p, total in presenca.faltas_seguidas_da_turma(meus, realizadas)}
    return {
        "formador": formador,
        "ciclo": ciclo,
        "minha_proxima": minhas[0] if minhas else None,
        "minhas": minhas,
        "agenda": previstas[:6],
        "minhas_trocas": _trocas_do_formador(formador, previstas),
        "minimo_de_faltas": presenca.MINIMO_DE_FALTAS_SEGUIDAS,
        "frentes": responsabilidades.frentes_do_formador(formador.pk, ciclo.pk),
        "meus_perseverantes": montar_meus_perseverantes(linhas_frequencia, faltas),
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
LISTA_SEM_RESPONSAVEL = "sem-responsavel"

# Já aparecem no início por outro caminho (item a item ou pela distribuição).
LISTAS_FORA_DA_ATENCAO = (LISTA_SEM_PRESENCA, LISTA_SEM_RESPONSAVEL)
# O formador só consulta as listas de perseverantes.
LISTAS_DO_FORMADOR = (LISTA_FALTAS_SEGUIDAS, LISTA_FREQUENCIA_BAIXA, LISTA_SEM_RESPONSAVEL)

ABA_PERSEVERANTES = "perseverantes"
ABA_FRENTES = "frentes"


def formador_do_usuario(usuario_id):
    return cronograma.formador_do_usuario(usuario_id)


# Regras que recebem listas simples e rodam sem banco (NFM001).


def pendencias_da_distribuicao(sem_responsavel, sem_frente):
    """[{chave, total, texto, aba}] do que falta distribuir; o que está zerado não entra (RN010)."""
    candidatos = [
        ("sem-responsavel", len(sem_responsavel), "perseverantes sem responsável", ABA_PERSEVERANTES),
        ("sem-frente", len(sem_frente), "formadores sem frente", ABA_FRENTES),
    ]
    return [
        {"chave": chave, "total": total, "texto": texto, "aba": aba}
        for chave, total, texto, aba in candidatos
        if total
    ]


def perseverantes_sem_responsavel(perseverantes, responsaveis):
    """Dos perseverantes, os que não aparecem em {perseverante_id: Formador}."""
    return [perseverante for perseverante in perseverantes if perseverante.pk not in responsaveis]


def com_responsavel(itens, responsaveis):
    """[(perseverante, valor)] -> [(perseverante, valor, Formador ou None)]."""
    return [(perseverante, valor, responsaveis.get(perseverante.pk)) for perseverante, valor in itens]


def do_formador(itens, formador_id):
    """Filtro "só os meus": das linhas (perseverante, valor, responsável), as dele."""
    return [item for item in itens if item[2] is not None and item[2].pk == formador_id]


def montar_meus_perseverantes(linhas_frequencia, faltas):
    """[{perseverante, percentual, faltas}] do formador, por nome.

    linhas_frequencia: [(perseverante, {situacao: total})]; faltas: {perseverante_id: faltas} só de quem
    tem 2 ou mais seguidas (o resto fica None). percentual None: ainda sem presença lançada (RN006).
    """
    return [
        {
            "perseverante": perseverante,
            "percentual": presenca.percentual_de_presenca(contagem),
            "faltas": faltas.get(perseverante.pk),
        }
        for perseverante, contagem in sorted(linhas_frequencia, key=lambda linha: linha[0].nome.lower())
    ]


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


def listas_da_turma(ciclo, chaves=None, formador_id=None):
    """As listas fixas da turma, na ordem em que a tela mostra.

    chaves: só estas listas (o formador vê as de perseverantes); formador_id: "só os meus"
    nas listas com responsável (a de sem responsável, por definição, não tem dono).
    """
    formacoes = cronograma.listar_formacoes_do_ciclo(ciclo)
    realizadas = [f for f in formacoes if f.situacao == Formacao.Situacao.REALIZADA]
    perseverantes = cadastros.listar_perseverantes_ativos(ciclo.pk)
    linhas_frequencia, _ = presenca.frequencia_da_turma(perseverantes)
    listas = _montar_listas(
        formacoes,
        perseverantes,
        linhas_frequencia,
        cronograma.carga_por_formador(ciclo),
        presenca.formacoes_sem_presenca(realizadas),
        responsabilidades.responsaveis_dos_perseverantes(ciclo.pk),
    )
    if chaves is not None:
        listas = [lista for lista in listas if lista["chave"] in chaves]
    if formador_id is not None:
        for lista in listas:
            if lista["chave"] in (LISTA_FALTAS_SEGUIDAS, LISTA_FREQUENCIA_BAIXA):
                lista["itens"] = do_formador(lista["itens"], formador_id)
    return listas


def _montar_listas(formacoes, perseverantes, linhas_frequencia, carga, sem_presenca, responsaveis):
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
            "itens": com_responsavel(presenca.faltas_seguidas_da_turma(perseverantes, realizadas), responsaveis),
        },
        {
            "chave": LISTA_FREQUENCIA_BAIXA,
            "titulo": "Frequência baixa",
            "regra": (
                f"Perseverantes ativos com menos de {presenca.FREQUENCIA_MINIMA}% de presença "
                "entre as presenças já lançadas na turma."
            ),
            "itens": com_responsavel(presenca.abaixo_da_frequencia(linhas_frequencia), responsaveis),
        },
        {
            "chave": LISTA_SEM_RESPONSAVEL,
            "titulo": "Perseverantes sem responsável",
            "regra": "Perseverantes ativos da turma que ainda não têm um formador responsável por acompanhá-los.",
            "itens": perseverantes_sem_responsavel(perseverantes, responsaveis),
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

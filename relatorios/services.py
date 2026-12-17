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
    da_turma = responsabilidades.responsabilidades_do_ciclo(ciclo.pk, hoje or timezone.localdate())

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
        "responsabilidades": da_turma,
        "responsaveis": linhas_de_responsaveis(da_turma),
    }


def linhas_de_responsaveis(da_turma):
    """[(nome do perseverante, nome do responsável ou "Sem responsável")], por nome. Sem banco (NFM001)."""
    linhas = [
        (perseverante.nome, linha["formador"].nome)
        for linha in da_turma["formadores"]
        for perseverante in linha["perseverantes"]
    ]
    linhas += [(perseverante.nome, "Sem responsável") for perseverante in da_turma["sem_responsavel"]]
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
    da_turma = responsabilidades.responsabilidades_do_ciclo(ciclo.pk, hoje)
    return {
        "ciclo": ciclo,
        "proxima": proxima,
        "dias_ate_proxima": (proxima.data - hoje).days if proxima else None,
        "avisos_proxima": cronograma.avisos_da_formacao(proxima) if proxima else [],
        "sem_formador": sem_formador,
        "sem_presenca": sem_presenca,
        "responsabilidades_pendentes": pendencias_das_responsabilidades(
            da_turma["sem_responsavel"], da_turma["sem_frente"]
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


# ---------- Pendências das responsabilidades (RN010: só avisam) ----------

ABA_PERSEVERANTES = "perseverantes"
ABA_FRENTES = "frentes"


# Regras que recebem listas simples e rodam sem banco (NFM001).


def pendencias_das_responsabilidades(sem_responsavel, sem_frente):
    """[{chave, total, texto, rotulo, aba}] do que falta distribuir; o que está zerado não entra (RN010).

    texto acompanha o total ("1 formador sem frente"); rotulo é o nome da lista, sempre no plural.
    """
    candidatos = [
        ("sem-responsavel", sem_responsavel, "perseverante sem responsável", "perseverantes sem responsável", ABA_PERSEVERANTES),
        ("sem-frente", sem_frente, "formador sem frente", "formadores sem frente", ABA_FRENTES),
    ]
    return [
        {"chave": chave, "total": len(itens), "texto": um if len(itens) == 1 else varios, "rotulo": varios, "aba": aba}
        for chave, itens, um, varios, aba in candidatos
        if itens
    ]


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


def agenda_do_inicio(hoje, mes=None):
    """Calendário do mês e próximas formações: aparecem na tela inicial dos dois perfis."""
    return {
        "calendario": cronograma.calendario_do_mes(mes, hoje),
        "proximas": cronograma.proximas_formacoes(hoje),
    }

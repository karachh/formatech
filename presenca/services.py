from django.core.exceptions import ValidationError

from cadastros import services as cadastros
from cronograma import services as cronograma
from cronograma.models import Formacao

from . import repositories
from .models import Presenca

MENSAGEM_CANCELADA = "Formação cancelada não tem presença."


def buscar_formacao(formacao_id):
    return cronograma.buscar_formacao(formacao_id)


def grade_de_presenca(formacao):
    """[(perseverante, situacao)] com os perseverantes ativos do ciclo da formação.

    Quem já tem presença lançada vem com a situação salva;
    quem ainda não tem vem como presente.
    """
    if formacao.situacao == Formacao.Situacao.CANCELADA:
        raise ValidationError(MENSAGEM_CANCELADA)
    ciclo = cronograma.ciclo_da_formacao(formacao)
    if ciclo is None:
        raise ValidationError(cronograma.MENSAGEM_SEM_CICLO)
    salvas = repositories.situacoes_da_formacao(formacao.pk)
    return [
        (perseverante, salvas.get(perseverante.pk, Presenca.Situacao.PRESENTE))
        for perseverante in cadastros.listar_perseverantes_ativos(ciclo.pk)
    ]


def lancar_presencas(formacao_id, situacoes):
    """Grava a presença da turma inteira de uma vez (RF014, NFR001).

    situacoes: {perseverante_id: situacao}. Só aceita perseverantes da grade.
    """
    formacao = buscar_formacao(formacao_id)
    da_grade = {perseverante.pk for perseverante, _ in grade_de_presenca(formacao)}
    if not set(situacoes) <= da_grade:
        raise ValidationError("A lista tem perseverante que não é da turma desta formação.")
    if not set(situacoes.values()) <= set(Presenca.Situacao.values):
        raise ValidationError("Selecione uma situação válida para cada perseverante.")
    repositories.salvar_presencas(formacao.pk, situacoes)
    return formacao


def listar_ciclos():
    return cadastros.listar_ciclos()


def buscar_ciclo_padrao(data):
    return cadastros.buscar_ciclo_padrao(data)


def listar_perseverantes_do_ciclo(ciclo_id):
    return cadastros.listar_perseverantes(ciclo_id)


def frequencia_do_perseverante(perseverante):
    return repositories.contar_presencas_por_perseverante([perseverante.pk])[perseverante.pk]


def frequencia_da_turma(perseverantes):
    """([(perseverante, contagem)], totais da turma), com contagem {situacao: total}."""
    perseverantes = list(perseverantes)
    contagens = repositories.contar_presencas_por_perseverante([perseverante.pk for perseverante in perseverantes])
    linhas = [(perseverante, contagens[perseverante.pk]) for perseverante in perseverantes]
    totais = dict.fromkeys(Presenca.Situacao.values, 0)
    for _, contagem in linhas:
        for situacao, total in contagem.items():
            totais[situacao] += total
    return linhas, totais


def formacoes_sem_presenca(formacoes):
    """Das formações informadas, as que ainda não têm presença lançada."""
    lancadas = repositories.formacoes_com_presenca([formacao.pk for formacao in formacoes])
    return [formacao for formacao in formacoes if formacao.pk not in lancadas]


# ---------- Resumo da presença (tela de lançar e mensagem depois de gravar) ----------

ROTULOS_DO_RESUMO = {
    Presenca.Situacao.PRESENTE: ("presente", "presentes"),
    Presenca.Situacao.AUSENTE: ("ausente", "ausentes"),
    Presenca.Situacao.JUSTIFICADO: ("justificado", "justificados"),
}


def contar_situacoes(situacoes):
    """{situacao: total} a partir de uma lista de situações. Sem banco (NFM001)."""
    contagem = dict.fromkeys(Presenca.Situacao.values, 0)
    for situacao in situacoes:
        if situacao in contagem:
            contagem[situacao] += 1
    return contagem


def resumo_da_presenca(situacoes):
    """'18 presentes · 2 ausentes · 1 justificado': o mesmo texto que o JS da tela monta."""
    contagem = contar_situacoes(situacoes)
    partes = []
    for situacao, (singular, plural) in ROTULOS_DO_RESUMO.items():
        total = contagem[situacao]
        partes.append(f"{total} {singular if total == 1 else plural}")
    return " · ".join(partes)


# ---------- Regras das listas (relatorios/listas): sem banco, recebem listas simples ----------

MINIMO_DE_FALTAS_SEGUIDAS = 2
FREQUENCIA_MINIMA = 75


def faltas_seguidas(situacoes):
    """Quantas faltas não justificadas seguidas fecham a lista de situações.

    situacoes: da formação mais antiga para a mais recente. A contagem anda de trás
    para frente e para na primeira que não é "ausente": presença ou falta
    justificada interrompem a sequência.
    """
    total = 0
    for situacao in reversed(situacoes):
        if situacao != Presenca.Situacao.AUSENTE:
            break
        total += 1
    return total


def com_faltas_seguidas(linhas, minimo=MINIMO_DE_FALTAS_SEGUIDAS):
    """[(pessoa, faltas)] de quem está com `minimo` ou mais faltas seguidas, mais faltas primeiro.

    linhas: [(pessoa, [situacoes da mais antiga para a mais recente])].
    """
    resultado = [(pessoa, faltas_seguidas(situacoes)) for pessoa, situacoes in linhas]
    resultado = [(pessoa, faltas) for pessoa, faltas in resultado if faltas >= minimo]
    return sorted(resultado, key=lambda par: -par[1])


def percentual_de_presenca(contagem):
    """Presenças sobre tudo o que foi lançado, em % inteiro; None sem nada lançado (RN006)."""
    lancadas = sum(contagem.values())
    if not lancadas:
        return None
    return round(100 * contagem[Presenca.Situacao.PRESENTE] / lancadas)


def abaixo_da_frequencia(linhas, minimo=FREQUENCIA_MINIMA):
    """[(pessoa, percentual)] de quem tem presença lançada e está abaixo do mínimo, menor primeiro.

    linhas: [(pessoa, {situacao: total})], o formato de frequencia_da_turma.
    """
    resultado = [(pessoa, percentual_de_presenca(contagem)) for pessoa, contagem in linhas]
    resultado = [(pessoa, pct) for pessoa, pct in resultado if pct is not None and pct < minimo]
    return sorted(resultado, key=lambda par: par[1])


def faltas_seguidas_da_turma(perseverantes, formacoes):
    """[(perseverante, faltas)] com 2 ou mais faltas seguidas nas formações informadas.

    formacoes: as realizadas do ciclo, em ordem de data. Só entram as formações em que
    a pessoa tem presença lançada (formação sem lançamento não conta nem quebra a sequência).
    """
    ordem = [formacao.pk for formacao in formacoes]
    lancadas = repositories.situacoes_das_formacoes(ordem)
    linhas = [
        (perseverante, [lancadas[(perseverante.pk, f)] for f in ordem if (perseverante.pk, f) in lancadas])
        for perseverante in perseverantes
    ]
    return com_faltas_seguidas(linhas)

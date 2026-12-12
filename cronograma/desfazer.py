"""Desfazer das ações do cronograma (usa core/desfazer.py para guardar o token).

Cada ação guarda só JSON simples. A regra "ainda dá para desfazer?" são funções puras
(sem banco, NFM001): comparam o que a ação deixou com o estado atual. Quem fala com o
banco são as funções `desfazer_*`, chamadas pela view dentro de transaction.atomic()
(NFR001). RN007: desfazer uma troca registra uma NOVA TrocaFormador, nunca apaga a anterior.
"""

from django.utils import timezone

from . import repositories
from .models import Formacao

MENSAGEM_ALTERADA = "Não dá mais para desfazer: a formação foi alterada."

ESCALAR, TROCAR, SITUACAO = "escalar", "trocar", "situacao"


class NaoDaMaisParaDesfazer(Exception):
    """Alguém mudou a formação depois da ação (ou o registro não serve mais)."""

    def __init__(self, mensagem=MENSAGEM_ALTERADA):
        super().__init__(mensagem)
        self.mensagem = mensagem


# ---------- Dados guardados (JSON simples) ----------

def dados_de_escalacao(formacao_id, formador_id):
    return {"acao": ESCALAR, "formacao_id": formacao_id, "formador_id": formador_id}


def dados_de_troca(formacao_id, anterior_id, novo_id):
    return {"acao": TROCAR, "formacao_id": formacao_id, "anterior_id": anterior_id, "novo_id": novo_id}


def dados_de_situacao(situacao, anteriores):
    """anteriores: {formacao_id: situação antes}; as chaves viram texto no JSON."""
    return {"acao": SITUACAO, "situacao": situacao, "anteriores": {str(k): v for k, v in anteriores.items()}}


# ---------- Regras: ainda dá para desfazer? (puras) ----------

def escalacao_pode_voltar(dados, formador_atual_id):
    """Só se a formação ainda está com o formador que a ação escalou."""
    return formador_atual_id is not None and formador_atual_id == dados["formador_id"]


def troca_pode_voltar(dados, formador_atual_id):
    """Só se o formador atual ainda é o que entrou na troca."""
    return formador_atual_id == dados["novo_id"]


def situacoes_a_restaurar(dados, situacoes_atuais):
    """{formacao_id: situação anterior} só das que continuam na situação que a ação deixou.

    situacoes_atuais: {formacao_id: situação de agora}; formação que sumiu não entra.
    """
    return {
        int(chave): anterior
        for chave, anterior in dados["anteriores"].items()
        if situacoes_atuais.get(int(chave)) == dados["situacao"]
    }


# ---------- Execução (chamar dentro de transaction.atomic()) ----------

def _formacao(formacao_id):
    try:
        return repositories.buscar_formacao_para_alterar(formacao_id)
    except Formacao.DoesNotExist:
        raise NaoDaMaisParaDesfazer()


def desfazer_escalacao(dados):
    formacao = _formacao(dados["formacao_id"])
    if not escalacao_pode_voltar(dados, formacao.formador_id):
        raise NaoDaMaisParaDesfazer()
    formacao.formador = None
    repositories.salvar_formacao(formacao)
    return "Escalação desfeita: a formação voltou a ficar sem formador."


def desfazer_troca(dados):
    formacao = _formacao(dados["formacao_id"])
    if not troca_pode_voltar(dados, formacao.formador_id):
        raise NaoDaMaisParaDesfazer()
    anterior = repositories.buscar_formador_ativo(dados["anterior_id"])
    if anterior is None:
        raise NaoDaMaisParaDesfazer("Não dá mais para desfazer: o formador anterior está inativo.")
    repositories.trocar_formador_da_formacao(formacao, anterior, timezone.localdate())
    return f"Troca desfeita: {anterior.nome} voltou para a formação."


def desfazer_situacoes(dados):
    formacoes = repositories.listar_formacoes_para_alterar([int(k) for k in dados["anteriores"]])
    restaurar = situacoes_a_restaurar(dados, {f.pk: f.situacao for f in formacoes})
    if not restaurar:
        raise NaoDaMaisParaDesfazer()
    for formacao in formacoes:
        if formacao.pk in restaurar:
            formacao.situacao = restaurar[formacao.pk]
            repositories.salvar_formacao(formacao)
    total, pedidas = len(restaurar), len(dados["anteriores"])
    texto = "1 formação voltou" if total == 1 else f"{total} formações voltaram"
    fora = pedidas - total
    resto = f" ({fora} {'foi alterada' if fora == 1 else 'foram alteradas'} depois e não {'mudou' if fora == 1 else 'mudaram'})" if fora else ""
    return f"Desfeito: {texto} à situação anterior{resto}."


EXECUTORES = {ESCALAR: desfazer_escalacao, TROCAR: desfazer_troca, SITUACAO: desfazer_situacoes}


def desfazer(dados):
    """Executa o inverso da ação guardada em `dados` e devolve a mensagem de sucesso."""
    executor = EXECUTORES.get(dados.get("acao")) if isinstance(dados, dict) else None
    if executor is None:
        raise NaoDaMaisParaDesfazer("Não dá mais para desfazer.")
    return executor(dados)

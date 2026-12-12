"""Regras da distribuição, sem banco (NFM001).

As funções daqui recebem listas e dicionários já buscados pelo serviço e não
consultam o banco: dá para testá-las com objetos em memória.

RN010: os avisos de distribuição são aviso, nunca bloqueio. Nenhuma função
daqui levanta exceção por causa deles; só os devolve.
"""

from dataclasses import dataclass, field

from django.core.exceptions import ValidationError

PERSEVERANTE_SEM_RESPONSAVEL = "perseverante_sem_responsavel"
FORMADOR_INATIVO_COM_PERSEVERANTES = "formador_inativo_com_perseverantes"
FORMADOR_SEM_FRENTE = "formador_sem_frente"
FRENTE_SEM_FORMADOR = "frente_sem_formador"

TIPOS_DE_AVISO = [
    PERSEVERANTE_SEM_RESPONSAVEL,
    FORMADOR_INATIVO_COM_PERSEVERANTES,
    FORMADOR_SEM_FRENTE,
    FRENTE_SEM_FORMADOR,
]

MENSAGEM_TURMA_ENCERRADA = "Turma encerrada: a distribuição dela é só consulta."


@dataclass(frozen=True)
class Aviso:
    """RN010: um ponto a resolver na distribuição. `alvo` é o objeto de que se fala."""

    tipo: str
    texto: str
    alvo: object = None


@dataclass
class Resultado:
    """O que uma mudança de responsável fez.

    atribuidos: perseverantes que mudaram; sem_mudanca: os que já estavam assim;
    anteriores: {perseverante_id: formador_id ou None} dos que mudaram, para o desfazer.
    """

    atribuidos: list = field(default_factory=list)
    sem_mudanca: list = field(default_factory=list)
    anteriores: dict = field(default_factory=dict)


@dataclass
class Plano:
    """O que gravar: quem fechar, quem abrir com qual formador e o estado de antes."""

    mudam: list
    sem_mudanca: list
    fechar: list
    abrir: list
    anteriores: dict


# ---------- Identificadores vindos da tela ----------


def ids(valores):
    """Converte para int, sem repetir e na ordem dada. Valor inválido é erro de entrada."""
    vistos = []
    for valor in valores or []:
        try:
            numero = int(valor)
        except (TypeError, ValueError):
            raise ValidationError("Identificador inválido.")
        if numero not in vistos:
            vistos.append(numero)
    return vistos


def id_ou_nada(valor):
    """O formador de um `anteriores`: int ou None ("" e None são "sem responsável")."""
    if valor in (None, ""):
        return None
    try:
        return int(valor)
    except (TypeError, ValueError):
        raise ValidationError("Identificador inválido.")


# ---------- Quem muda ao atribuir, remover ou restaurar ----------


def planejar_mudancas(atuais, destinos):
    """atuais: {perseverante_id: formador_id} dos acompanhamentos abertos (quem não tem, não aparece).
    destinos: {perseverante_id: formador_id ou None} pedido na tela.

    O mesmo responsável não muda nada; senão fecha o aberto (se houver) e abre outro (se o destino
    não for "sem responsável"). RN007: a troca é um fato novo, nunca a sobrescrita do anterior.
    """
    mudam, sem_mudanca, fechar, abrir, anteriores = [], [], [], [], {}
    for perseverante_id, destino in destinos.items():
        atual = atuais.get(perseverante_id)
        if atual == destino:
            sem_mudanca.append(perseverante_id)
            continue
        mudam.append(perseverante_id)
        anteriores[perseverante_id] = atual
        if atual is not None:
            fechar.append(perseverante_id)
        if destino is not None:
            abrir.append((perseverante_id, destino))
    return Plano(mudam, sem_mudanca, fechar, abrir, anteriores)


def conferir_perseverantes(pedidos, da_turma, exigir_ativos=True):
    """pedidos: ids escolhidos; da_turma: {id: Perseverante} da turma do primeiro escolhido.

    Perseverante de outra turma (ou que não existe) é erro; inativo também, quando exigir_ativos.
    """
    if any(perseverante_id not in da_turma for perseverante_id in pedidos):
        raise ValidationError("Todos os perseverantes escolhidos precisam ser da mesma turma.")
    if exigir_ativos:
        inativos = [da_turma[p].nome for p in pedidos if not da_turma[p].ativo]
        if inativos:
            raise ValidationError(f"Perseverante inativo não recebe responsável: {', '.join(inativos)}.")


def conferir_turma_aberta(ciclo):
    """Turma encerrada é só consulta: atribuir, remover e definir frentes recusam."""
    if ciclo.situacao == ciclo.Situacao.ENCERRADO:
        raise ValidationError(MENSAGEM_TURMA_ENCERRADA)


def planejar_frentes(atuais, novas):
    """atuais e novas: ids de frentes. Devolve (incluir, excluir), cada um em ordem crescente."""
    atuais, novas = set(atuais), set(novas)
    return sorted(novas - atuais), sorted(atuais - novas)


# ---------- Visão geral da turma ----------


def _plural(quantidade, singular, plural):
    return f"{quantidade} {singular if quantidade == 1 else plural}"


def avisos_da_distribuicao(formadores, perseverantes, frentes, frentes_por_formador, responsaveis):
    """RN010: tudo o que falta na distribuição, sem bloquear nada.

    formadores: todos (ativos e inativos); perseverantes: os ativos da turma; frentes: as ativas;
    frentes_por_formador: {formador_id: [Frente ativa]} na turma; responsaveis: {perseverante_id: Formador}.
    """
    avisos = []
    for perseverante in perseverantes:
        if perseverante.pk not in responsaveis:
            avisos.append(Aviso(PERSEVERANTE_SEM_RESPONSAVEL, f"{perseverante.nome} está sem responsável.", perseverante))

    carga = carga_por_formador(perseverantes, responsaveis)
    for formador in formadores:
        if not formador.ativo and carga.get(formador.pk):
            texto = (f"{formador.nome} está inativo e ainda acompanha "
                     f"{_plural(carga[formador.pk], 'perseverante', 'perseverantes')}.")
            avisos.append(Aviso(FORMADOR_INATIVO_COM_PERSEVERANTES, texto, formador))

    for formador in formadores:
        if formador.ativo and not frentes_por_formador.get(formador.pk):
            avisos.append(Aviso(FORMADOR_SEM_FRENTE, f"{formador.nome} não tem frente nesta turma.", formador))

    com_formador = _frentes_com_formador_ativo(formadores, frentes_por_formador)
    for frente in frentes:
        if frente.pk not in com_formador:
            avisos.append(Aviso(FRENTE_SEM_FORMADOR, f"A frente “{frente.nome}” não tem formador nesta turma.", frente))
    return avisos


def carga_por_formador(perseverantes, responsaveis):
    """{formador_id: quantos dos perseverantes dados ele acompanha}. Calculado, nunca guardado (RN005)."""
    carga = {}
    for perseverante in perseverantes:
        formador = responsaveis.get(perseverante.pk)
        if formador is not None:
            carga[formador.pk] = carga.get(formador.pk, 0) + 1
    return carga


def _frentes_com_formador_ativo(formadores, frentes_por_formador):
    ativos = {formador.pk for formador in formadores if formador.ativo}
    return {frente.pk for formador_id, lista in frentes_por_formador.items() if formador_id in ativos for frente in lista}


def montar_distribuicao(ciclo, formadores, perseverantes, frentes, frentes_por_formador, responsaveis):
    """O dicionário de distribuicao_do_ciclo, a partir dos dados já buscados (mesmas entradas dos avisos)."""
    por_formador = {}
    for perseverante in perseverantes:
        formador = responsaveis.get(perseverante.pk)
        if formador is not None:
            por_formador.setdefault(formador.pk, []).append(perseverante)

    linhas = [
        {
            "formador": formador,
            "frentes": frentes_por_formador.get(formador.pk, []),
            "perseverantes": por_formador.get(formador.pk, []),
            "carga": len(por_formador.get(formador.pk, [])),
        }
        for formador in formadores
        if formador.ativo or por_formador.get(formador.pk)
    ]
    ativos = [formador for formador in formadores if formador.ativo]
    return {
        "ciclo": ciclo,
        "editavel": ciclo.situacao != ciclo.Situacao.ENCERRADO,
        "formadores": linhas,
        "sem_responsavel": [p for p in perseverantes if p.pk not in responsaveis],
        "sem_frente": [f for f in ativos if not frentes_por_formador.get(f.pk)],
        "frentes": [
            {"frente": frente, "formadores": [f for f in ativos if any(x.pk == frente.pk for x in frentes_por_formador.get(f.pk, []))]}
            for frente in frentes
        ],
        "avisos": avisos_da_distribuicao(formadores, perseverantes, frentes, frentes_por_formador, responsaveis),
    }

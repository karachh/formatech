"""Regras das responsabilidades, sem banco (NFM001).

As funções daqui recebem listas e dicionários já buscados pelo serviço e não
consultam o banco: dá para testá-las com objetos em memória.

RN010: os avisos de responsabilidades são aviso, nunca bloqueio. Nenhuma função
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

MENSAGEM_TURMA_ENCERRADA = "Turma encerrada: as responsabilidades dela são só consulta."


@dataclass(frozen=True)
class Aviso:
    """RN010: um ponto a resolver nas responsabilidades. `alvo` é o objeto de que se fala."""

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

    sem_mudanca: list
    fechar: list
    abrir: list
    anteriores: dict


# ---------- Identificadores vindos da tela ----------


def ids(valores):
    """Converte para int, sem repetir e na ordem dada. Valor inválido é erro de entrada."""
    try:
        return list(dict.fromkeys(int(valor) for valor in valores or []))
    except (TypeError, ValueError):
        raise ValidationError("Identificador inválido.")


def id_ou_nada(valor):
    """O formador de um `anteriores`: int ou None ("" e None são "sem responsável")."""
    return None if valor in (None, "") else ids([valor])[0]


# ---------- Quem muda ao atribuir, remover ou restaurar ----------


def planejar_mudancas(atuais, destinos):
    """atuais: {perseverante_id: formador_id} dos acompanhamentos abertos (quem não tem, não aparece).
    destinos: {perseverante_id: formador_id ou None} pedido na tela.

    O mesmo responsável não muda nada; senão fecha o aberto (se houver) e abre outro (se o destino
    não for "sem responsável"). RN007: a troca é um fato novo, nunca a sobrescrita do anterior.
    """
    sem_mudanca, fechar, abrir, anteriores = [], [], [], {}
    for perseverante_id, destino in destinos.items():
        atual = atuais.get(perseverante_id)
        if atual == destino:
            sem_mudanca.append(perseverante_id)
            continue
        anteriores[perseverante_id] = atual
        if atual is not None:
            fechar.append(perseverante_id)
        if destino is not None:
            abrir.append((perseverante_id, destino))
    return Plano(sem_mudanca, fechar, abrir, anteriores)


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
    """Turma encerrada é só consulta: atribuir, remover e definir frentes ou ministérios recusam."""
    if ciclo.situacao == ciclo.Situacao.ENCERRADO:
        raise ValidationError(MENSAGEM_TURMA_ENCERRADA)


def planejar_conjunto(atuais, novas):
    """atuais e novas: ids (de frentes ou de ministérios). Devolve (incluir, excluir), cada um em ordem crescente."""
    atuais, novas = set(atuais), set(novas)
    return sorted(novas - atuais), sorted(atuais - novas)


# ---------- Visão geral da turma ----------


def _plural(quantidade, singular, plural):
    return f"{quantidade} {singular if quantidade == 1 else plural}"


def avisos_das_responsabilidades(formadores, perseverantes, frentes, frentes_por_formador, responsaveis):
    """RN010: tudo o que falta nas responsabilidades, sem bloquear nada.

    formadores: todos (ativos e inativos); perseverantes: os ativos da turma; frentes: as ativas;
    frentes_por_formador: {formador_id: [Frente ativa]} na turma; responsaveis: {perseverante_id: Formador}.
    """
    avisos = []
    for perseverante in perseverantes:
        if perseverante.pk not in responsaveis:
            avisos.append(Aviso(PERSEVERANTE_SEM_RESPONSAVEL, f"{perseverante.nome} está sem responsável.", perseverante))

    por_formador = _perseverantes_por_formador(perseverantes, responsaveis)
    for formador in formadores:
        if not formador.ativo and formador.pk in por_formador:
            texto = (f"{formador.nome} está inativo e ainda acompanha "
                     f"{_plural(len(por_formador[formador.pk]), 'perseverante', 'perseverantes')}.")
            avisos.append(Aviso(FORMADOR_INATIVO_COM_PERSEVERANTES, texto, formador))

    for formador in formadores:
        if formador.ativo and not frentes_por_formador.get(formador.pk):
            avisos.append(Aviso(FORMADOR_SEM_FRENTE, f"{formador.nome} não tem frente nesta turma.", formador))

    com_formador = _frentes_com_formador_ativo(formadores, frentes_por_formador)
    for frente in frentes:
        if frente.pk not in com_formador:
            avisos.append(Aviso(FRENTE_SEM_FORMADOR, f"A frente “{frente.nome}” não tem formador nesta turma.", frente))
    return avisos


def _perseverantes_por_formador(perseverantes, responsaveis):
    """{formador_id: [Perseverante]}: a carga é o tamanho da lista, calculada e nunca guardada (RN005)."""
    por_formador = {}
    for perseverante in perseverantes:
        formador = responsaveis.get(perseverante.pk)
        if formador is not None:
            por_formador.setdefault(formador.pk, []).append(perseverante)
    return por_formador


def _frentes_com_formador_ativo(formadores, frentes_por_formador):
    ativos = {formador.pk for formador in formadores if formador.ativo}
    return {frente.pk for formador_id, lista in frentes_por_formador.items() if formador_id in ativos for frente in lista}


def montar_responsabilidades(
    ciclo, formadores, perseverantes, frentes, frentes_por_formador, responsaveis,
    ministerios=(), ministerios_por_formador=None,
):
    """O dicionário de responsabilidades_do_ciclo, a partir dos dados já buscados (mesmas entradas dos avisos).

    Ministério é 0 ou mais por formador: não ter nenhum não gera aviso.
    """
    ministerios_por_formador = ministerios_por_formador or {}
    por_formador = _perseverantes_por_formador(perseverantes, responsaveis)
    linhas = [
        {
            "formador": formador,
            "frentes": frentes_por_formador.get(formador.pk, []),
            "ministerios": ministerios_por_formador.get(formador.pk, []),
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
        "ministerios": [
            {"ministerio": ministerio, "formadores": [f for f in ativos if any(x.pk == ministerio.pk for x in ministerios_por_formador.get(f.pk, []))]}
            for ministerio in ministerios
        ],
        "avisos": avisos_das_responsabilidades(formadores, perseverantes, frentes, frentes_por_formador, responsaveis),
    }

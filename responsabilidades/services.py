"""Frentes de cada formador por turma e o responsável de cada perseverante.

Os dados de cadastros (turmas, formadores, perseverantes) vêm de cadastros.services.
As regras (o que muda, quais avisos existem) ficam em regras.py e rodam sem banco (NFM001).
"""

from django.core.exceptions import ValidationError
from django.db import transaction

from cadastros import services as cadastros
from core.repositories import RegistroEmUso
from cadastros.models import Ciclo, Formador, Perseverante

from . import regras, repositories
from .models import MENSAGEM_FRENTE_REPETIDA, MENSAGEM_MINISTERIO_REPETIDO, Frente, Ministerio
from .regras import TIPOS_DE_AVISO, Aviso, Resultado  # noqa: F401  (parte do contrato)

MENSAGEM_MUDANCA_SIMULTANEA = "Outra pessoa mudou estas responsabilidades ao mesmo tempo. Recarregue a página e tente de novo."
MENSAGEM_DATA_ANTES_DO_INICIO = "A data da mudança é anterior ao início do acompanhamento atual."


# ---------- Frentes ----------


def listar_frentes(incluir_inativas=False):
    return repositories.listar_frentes(incluir_inativas)


def buscar_frente(frente_id):
    """Frente inexistente propaga Frente.DoesNotExist."""
    return repositories.buscar_frente(frente_id)


def cadastrar_frente(nome, descricao=""):
    return _validar_e_salvar_frente(Frente(nome=(nome or "").strip(), descricao=(descricao or "").strip()))


def editar_frente(frente_id, nome, descricao=""):
    frente = repositories.buscar_frente(frente_id)
    frente.nome, frente.descricao = (nome or "").strip(), (descricao or "").strip()
    return _validar_e_salvar_frente(frente)


def inativar_frente(frente_id):
    """A frente some das telas e das responsabilidades; as atribuições dela ficam guardadas."""
    frente = repositories.buscar_frente(frente_id)
    if not frente.ativa:
        raise ValidationError(f"A frente “{frente}” já está inativa.")
    frente.ativa = False
    return repositories.salvar_frente(frente)


def reativar_frente(frente_id):
    frente = repositories.buscar_frente(frente_id)
    if frente.ativa:
        raise ValidationError(f"A frente “{frente}” já está ativa.")
    frente.ativa = True
    return repositories.salvar_frente(frente)


def excluir_frente(frente_id):
    """Apaga uma frente cadastrada por engano. Se já foi atribuída a alguém, recusa: o caminho é inativar."""
    frente = repositories.buscar_frente(frente_id)
    try:
        repositories.excluir_frente(frente)
    except RegistroEmUso:
        raise ValidationError(f"A frente “{frente}” não pode ser excluída: já foi atribuída a formadores. Use Inativar.")
    return frente


def carregar_frentes(nomes, se_vazio=False):
    """Carga inicial: cria as frentes que ainda não existem. Devolve quantas foram criadas.

    se_vazio: só carrega se não houver nenhuma frente, nem inativa (o deploy usa isso para não
    recriar a cada publicação uma frente que o coordenador renomeou ou excluiu).
    """
    if se_vazio and repositories.listar_frentes(incluir_inativas=True):
        return 0
    criadas = 0
    for nome in nomes:
        nome = (nome or "").strip()
        if nome and not repositories.existe_frente(nome):
            cadastrar_frente(nome)
            criadas += 1
    return criadas


def _validar_e_salvar_frente(frente):
    # Sem full_clean() (NFM001): quem garante o nome único é a UNIQUE frente_nome_unico.
    frente.clean_fields()
    try:
        return repositories.salvar_frente(frente)
    except repositories.NomeDeFrenteEmUso:
        raise ValidationError({"nome": MENSAGEM_FRENTE_REPETIDA})


# ---------- Frentes de cada formador (por turma) ----------


def definir_frentes_do_formador(formador_id, ciclo_id, frente_ids):
    """Troca o conjunto inteiro de frentes ativas do formador na turma. Devolve as frentes que ficaram."""
    ciclo = _buscar_ciclo(ciclo_id)
    regras.conferir_turma_aberta(ciclo)
    formador = _buscar_formador(formador_id)
    frente_ids = regras.ids(frente_ids)
    if len(repositories.listar_frentes_ativas_por_ids(frente_ids)) != len(frente_ids):
        raise ValidationError({"frente_ids": "Escolha só frentes ativas."})
    if frente_ids and not formador.ativo:
        raise ValidationError(f"O formador “{formador}” está inativo e não recebe frentes.")

    incluir, excluir = regras.planejar_conjunto(repositories.ids_de_frentes_do_formador(formador.pk, ciclo.pk), frente_ids)
    try:
        with transaction.atomic():  # NFR001: o conjunto muda inteiro ou nada muda
            repositories.trocar_frentes_do_formador(formador.pk, ciclo.pk, incluir, excluir)
    except repositories.MudancaSimultanea:
        raise ValidationError(MENSAGEM_MUDANCA_SIMULTANEA)
    return repositories.frentes_do_formador(formador.pk, ciclo.pk)


def frentes_do_formador(formador_id, ciclo_id):
    """[Frente] ativas do formador na turma, por nome."""
    return repositories.frentes_do_formador(formador_id, ciclo_id)


def formadores_da_frente(frente_id, ciclo_id):
    """[Formador] da frente na turma, por nome."""
    return repositories.formadores_da_frente(frente_id, ciclo_id)


def frentes_por_formador(ciclo_id):
    """{formador_id: [Frente]} da turma (para tabelas, sem consulta por linha)."""
    return repositories.frentes_por_formador(ciclo_id)


# ---------- Ministérios ----------


def listar_ministerios(incluir_inativos=False):
    return repositories.listar_ministerios(incluir_inativos)


def buscar_ministerio(ministerio_id):
    """Ministério inexistente propaga Ministerio.DoesNotExist."""
    return repositories.buscar_ministerio(ministerio_id)


def cadastrar_ministerio(nome, descricao=""):
    return _validar_e_salvar_ministerio(Ministerio(nome=(nome or "").strip(), descricao=(descricao or "").strip()))


def editar_ministerio(ministerio_id, nome, descricao=""):
    ministerio = repositories.buscar_ministerio(ministerio_id)
    ministerio.nome, ministerio.descricao = (nome or "").strip(), (descricao or "").strip()
    return _validar_e_salvar_ministerio(ministerio)


def inativar_ministerio(ministerio_id):
    """O ministério some das telas e das responsabilidades; as atribuições dele ficam guardadas."""
    ministerio = repositories.buscar_ministerio(ministerio_id)
    if not ministerio.ativo:
        raise ValidationError(f"O ministério “{ministerio}” já está inativo.")
    ministerio.ativo = False
    return repositories.salvar_ministerio(ministerio)


def reativar_ministerio(ministerio_id):
    ministerio = repositories.buscar_ministerio(ministerio_id)
    if ministerio.ativo:
        raise ValidationError(f"O ministério “{ministerio}” já está ativo.")
    ministerio.ativo = True
    return repositories.salvar_ministerio(ministerio)


def excluir_ministerio(ministerio_id):
    """Apaga um ministério cadastrado por engano. Se já foi atribuído a alguém, recusa: o caminho é inativar."""
    ministerio = repositories.buscar_ministerio(ministerio_id)
    try:
        repositories.excluir_ministerio(ministerio)
    except RegistroEmUso:
        raise ValidationError(
            f"O ministério “{ministerio}” não pode ser excluído: já foi atribuído a formadores. Use Inativar."
        )
    return ministerio


def carregar_ministerios(nomes, se_vazio=False):
    """Carga inicial: cria os ministérios que ainda não existem. Devolve quantos foram criados.

    se_vazio: só carrega se não houver nenhum ministério, nem inativo (veja carregar_frentes).
    """
    if se_vazio and repositories.listar_ministerios(incluir_inativos=True):
        return 0
    criados = 0
    for nome in nomes:
        nome = (nome or "").strip()
        if nome and not repositories.existe_ministerio(nome):
            cadastrar_ministerio(nome)
            criados += 1
    return criados


def _validar_e_salvar_ministerio(ministerio):
    # Sem full_clean() (NFM001): quem garante o nome único é a UNIQUE ministerio_nome_unico.
    ministerio.clean_fields()
    try:
        return repositories.salvar_ministerio(ministerio)
    except repositories.NomeDeMinisterioEmUso:
        raise ValidationError({"nome": MENSAGEM_MINISTERIO_REPETIDO})


# ---------- Ministérios de cada formador (por turma) ----------


def definir_ministerios_do_formador(formador_id, ciclo_id, ministerio_ids):
    """Troca o conjunto inteiro de ministérios ativos do formador na turma (0 ou mais). Devolve os que ficaram."""
    ciclo = _buscar_ciclo(ciclo_id)
    regras.conferir_turma_aberta(ciclo)
    formador = _buscar_formador(formador_id)
    ministerio_ids = regras.ids(ministerio_ids)
    if len(repositories.listar_ministerios_ativos_por_ids(ministerio_ids)) != len(ministerio_ids):
        raise ValidationError({"ministerio_ids": "Escolha só ministérios ativos."})
    if ministerio_ids and not formador.ativo:
        raise ValidationError(f"O formador “{formador}” está inativo e não recebe ministérios.")

    atuais = repositories.ids_de_ministerios_do_formador(formador.pk, ciclo.pk)
    incluir, excluir = regras.planejar_conjunto(atuais, ministerio_ids)
    try:
        with transaction.atomic():  # NFR001: o conjunto muda inteiro ou nada muda
            repositories.trocar_ministerios_do_formador(formador.pk, ciclo.pk, incluir, excluir)
    except repositories.MudancaSimultanea:
        raise ValidationError(MENSAGEM_MUDANCA_SIMULTANEA)
    return repositories.ministerios_do_formador(formador.pk, ciclo.pk)


def ministerios_do_formador(formador_id, ciclo_id):
    """[Ministerio] ativos do formador na turma, por nome."""
    return repositories.ministerios_do_formador(formador_id, ciclo_id)


def ministerios_por_formador(ciclo_id):
    """{formador_id: [Ministerio]} da turma (para tabelas, sem consulta por linha)."""
    return repositories.ministerios_por_formador(ciclo_id)


# ---------- Responsável de cada perseverante ----------


def atribuir_perseverantes(formador_id, perseverante_ids, hoje):
    """O formador passa a acompanhar os perseverantes (todos ativos e da mesma turma). Devolve um Resultado."""
    formador = _buscar_formador(formador_id)
    if not formador.ativo:
        raise ValidationError(f"O formador “{formador}” está inativo e não recebe perseverantes.")
    pedidos = regras.ids(perseverante_ids)
    return _mudar(pedidos, {p: formador.pk for p in pedidos}, hoje, exigir_ativos=True)


def remover_responsavel(perseverante_ids, hoje):
    """Os perseverantes ficam sem responsável (o aberto é fechado com fim=hoje). Devolve um Resultado."""
    pedidos = regras.ids(perseverante_ids)
    return _mudar(pedidos, {p: None for p in pedidos}, hoje, exigir_ativos=False)


def restaurar_responsaveis(anteriores, hoje):
    """O desfazer: aplica de volta um `anteriores` ({perseverante_id: formador_id ou None}, chaves podem ser texto).

    Perseverante excluído nesse meio-tempo (NFC002) é ignorado. Devolve um Resultado (o desfazer do desfazer).
    """
    destinos = {regras.id_ou_nada(p): regras.id_ou_nada(f) for p, f in (anteriores or {}).items()}
    destinos.pop(None, None)
    existentes = {f.pk for f in cadastros.listar_formadores()}
    if any(f is not None and f not in existentes for f in destinos.values()):
        raise ValidationError("Um dos formadores a restaurar não existe mais.")
    return _mudar(list(destinos), destinos, hoje, exigir_ativos=False, ignorar_inexistentes=True)


def _mudar(pedidos, destinos, hoje, exigir_ativos, ignorar_inexistentes=False):
    if not pedidos and not ignorar_inexistentes:
        raise ValidationError("Escolha ao menos um perseverante.")
    da_turma = _perseverantes_da_turma(pedidos, ignorar_inexistentes)
    if da_turma is None:  # nada a restaurar, ou todos foram excluídos antes do desfazer
        return Resultado()
    if ignorar_inexistentes:
        pedidos = [p for p in pedidos if p in da_turma]
        destinos = {p: destinos[p] for p in pedidos}
    regras.conferir_perseverantes(pedidos, da_turma, exigir_ativos)
    regras.conferir_turma_aberta(next(iter(da_turma.values())).ciclo)

    plano = regras.planejar_mudancas(repositories.responsaveis_abertos(pedidos), destinos)
    try:
        with transaction.atomic():  # NFR001: o lote todo ou nada
            repositories.mudar_responsaveis(plano.fechar, plano.abrir, hoje)
    except repositories.MudancaSimultanea:
        raise ValidationError(MENSAGEM_MUDANCA_SIMULTANEA)
    except repositories.FimAntesDoInicio:
        raise ValidationError(MENSAGEM_DATA_ANTES_DO_INICIO)
    return Resultado(
        atribuidos=[da_turma[p] for p in plano.anteriores],
        sem_mudanca=[da_turma[p] for p in plano.sem_mudanca],
        anteriores=plano.anteriores,
    )


def _perseverantes_da_turma(pedidos, ignorar_inexistentes):
    """{id: Perseverante} da turma do primeiro perseverante encontrado (None se nenhum existe)."""
    for perseverante_id in pedidos:
        try:
            primeiro = cadastros.buscar_perseverante(perseverante_id)
        except Perseverante.DoesNotExist:
            if ignorar_inexistentes:
                continue
            raise ValidationError("Perseverante não encontrado.")
        return {p.pk: p for p in cadastros.listar_perseverantes(primeiro.ciclo_id)}
    return None


def responsavel_do_perseverante(perseverante_id):
    """O Formador do acompanhamento aberto, ou None."""
    return repositories.buscar_responsavel(perseverante_id)


def responsaveis_dos_perseverantes(ciclo_id):
    """{perseverante_id: Formador} da turma (para tabelas, sem consulta por linha). Sem responsável: não aparece."""
    return repositories.responsaveis_do_ciclo(ciclo_id)


def perseverantes_do_formador(formador_id, ciclo_id):
    """[Perseverante] ativos da turma que o formador acompanha, por nome."""
    return repositories.perseverantes_do_formador(formador_id, ciclo_id)


def historico_do_perseverante(perseverante_id):
    """[Acompanhamento] do perseverante, do mais recente ao mais antigo (RN007)."""
    return repositories.historico_do_perseverante(perseverante_id)


# ---------- Visão geral ----------


def responsabilidades_do_ciclo(ciclo_id, hoje):
    """Tudo o que a tela de responsabilidades mostra (veja regras.montar_responsabilidades).

    Sem ciclo_id, usa a turma de `hoje` (ou a próxima aberta); sem turma, devolve None. Turma encerrada vem com editavel=False.
    """
    ciclo = _buscar_ciclo(ciclo_id) if ciclo_id else cadastros.buscar_ciclo_padrao(hoje)
    if ciclo is None:
        return None
    return regras.montar_responsabilidades(
        ciclo,
        formadores=cadastros.listar_formadores(),
        perseverantes=cadastros.listar_perseverantes_ativos(ciclo.pk),
        frentes=repositories.listar_frentes(),
        frentes_por_formador=repositories.frentes_por_formador(ciclo.pk),
        responsaveis=repositories.responsaveis_do_ciclo(ciclo.pk),
        ministerios=repositories.listar_ministerios(),
        ministerios_por_formador=repositories.ministerios_por_formador(ciclo.pk),
    )


# ---------- Apoio ----------


def _buscar_ciclo(ciclo_id):
    try:
        return cadastros.buscar_ciclo(ciclo_id)
    except (Ciclo.DoesNotExist, TypeError, ValueError):
        raise ValidationError({"ciclo_id": "Selecione uma turma válida."})


def _buscar_formador(formador_id):
    try:
        return cadastros.buscar_formador(formador_id)
    except (Formador.DoesNotExist, TypeError, ValueError):
        raise ValidationError({"formador_id": "Selecione um formador válido."})

from django.core.exceptions import ValidationError
from django.db import transaction

from acesso import services as acesso
from core.repositories import RegistroEmUso

from . import repositories
from .models import (
    MENSAGEM_SOBREPOSICAO,
    MENSAGEM_TEMA_REPETIDO,
    ENCONTROS,
    Ciclo,
    Formador,
    Indicado,
    Perseverante,
    Tema,
)

MENSAGEM_USUARIO_VINCULADO = "Este usuário já está vinculado a outro formador."


def listar_ciclos():
    return repositories.listar_ciclos()


def buscar_ciclo(ciclo_id):
    return repositories.buscar_ciclo(ciclo_id)


def buscar_ciclo_da_data(data):
    """Ciclo que contém a data (RN002), ou None."""
    return repositories.buscar_ciclo_da_data(data)


def buscar_ciclo_padrao(data):
    """A turma que as telas abrem sem escolha: a que contém a data; se não houver, a próxima aberta; ou None."""
    return repositories.buscar_ciclo_da_data(data) or repositories.buscar_proximo_ciclo_aberto(data)


def abrir_ciclo(nome, inicio, fim):
    """Cria um ciclo (RF002). Levanta ValidationError com a mensagem para o usuário."""
    return _validar_e_salvar(Ciclo(nome=(nome or "").strip(), inicio=inicio, fim=fim))


def editar_ciclo(ciclo_id, nome, inicio, fim):
    """Altera nome e datas (RF002). Ciclo encerrado só aceita mudança no nome."""
    ciclo = repositories.buscar_ciclo(ciclo_id)
    if not ciclo.datas_editaveis and (inicio, fim) != (ciclo.inicio, ciclo.fim):
        raise ValidationError("Turma encerrada: as datas não podem ser alteradas.")
    # Só encurtar um dos lados pode deixar formação de fora.
    if inicio > ciclo.inicio or fim < ciclo.fim:
        _conferir_formacoes_dentro(ciclo, inicio, fim)
    ciclo.nome, ciclo.inicio, ciclo.fim = (nome or "").strip(), inicio, fim
    return _validar_e_salvar(ciclo)


def _conferir_formacoes_dentro(ciclo, inicio, fim):
    """RN002: a formação pertence à turma pela data; fora de todas, ela sumiria do cronograma."""
    # Import local: o cronograma já importa este módulo no topo.
    from cronograma import services as cronograma

    fora = sum(not inicio <= f.data <= fim for f in cronograma.listar_formacoes_do_ciclo(ciclo))
    if fora:
        raise ValidationError(
            f"As novas datas deixariam {_plural(fora, 'formação', 'formações')} fora da turma. "
            "Mude a data ou exclua essas formações antes."
        )


def encerrar_ciclo(ciclo_id):
    """Encerra um ciclo aberto (RF002)."""
    ciclo = repositories.buscar_ciclo(ciclo_id)
    if ciclo.situacao == Ciclo.Situacao.ENCERRADO:
        raise ValidationError(f"A turma “{ciclo}” já está encerrada.")
    ciclo.situacao = Ciclo.Situacao.ENCERRADO
    return repositories.salvar_ciclo(ciclo)


def excluir_ciclo(ciclo_id):
    """Apaga uma turma vazia. Com perseverantes ou formações, recusa e diz o que está vinculado."""
    # Import local: o cronograma já importa este módulo no topo.
    from cronograma import services as cronograma

    ciclo = repositories.buscar_ciclo(ciclo_id)
    vinculos = [
        _plural(repositories.contar_perseverantes(ciclo.pk), "perseverante", "perseverantes"),
        # RN002: a formação não guarda a turma; pertence a ela pela data.
        _plural(cronograma.numero_de_formacoes_do_ciclo(ciclo), "formação", "formações"),
    ]
    vinculos = [texto for texto in vinculos if texto]
    if vinculos:
        raise ValidationError(
            f"A turma “{ciclo}” não pode ser excluída: tem {' e '.join(vinculos)}. "
            "Exclua ou mude esses registros de turma antes."
        )
    try:
        repositories.excluir_ciclo(ciclo)
    except repositories.TurmaComVinculos:
        raise ValidationError(f"A turma “{ciclo}” ganhou um perseverante agora há pouco e não foi excluída.")
    return ciclo


def _plural(quantidade, singular, plural):
    if not quantidade:
        return ""
    return f"{quantidade} {singular if quantidade == 1 else plural}"


def _validar_e_salvar(ciclo):
    # Sem full_clean(): ele consulta o banco para checar a sobreposição, e o NFM001
    # exige que a regra rode sem banco. Quem garante a RN002 é a EXCLUDE.
    ciclo.clean_fields()
    ciclo.clean()
    try:
        return repositories.salvar_ciclo(ciclo)
    except repositories.PeriodoOcupado:
        raise ValidationError(MENSAGEM_SOBREPOSICAO)


def listar_temas():
    return repositories.listar_temas()


def agrupar_temas_por_apostila(temas):
    """[(título, temas)]: uma entrada por apostila, pelo rótulo em ordem numérica, e os temas livres no fim.

    A ordem dentro de cada grupo é a da lista recebida (a ordenação escolhida na tela).
    """
    apostilas, livres = {}, []
    for tema in temas:
        if tema.tipo == Tema.Tipo.OPCIONAL:
            livres.append(tema)
        else:
            apostilas.setdefault(tema.rotulo.strip(), []).append(tema)

    def chave(rotulo):
        return (not rotulo.isdigit(), int(rotulo) if rotulo.isdigit() else 0, rotulo)

    grupos = [(f"Apostila {rotulo}" if rotulo else "Apostila sem número", apostilas[rotulo]) for rotulo in sorted(apostilas, key=chave)]
    if livres:
        grupos.append(("Temas livres", livres))
    return grupos


def buscar_tema(tema_id):
    return repositories.buscar_tema(tema_id)


def cadastrar_tema(nome, tipo, rotulo=""):
    """Cria um tema (RF005)."""
    return _validar_e_salvar_tema(Tema(nome=(nome or "").strip(), tipo=tipo, rotulo=(rotulo or "").strip()))


def editar_tema(tema_id, nome, tipo, rotulo=""):
    """Altera um tema (RF005)."""
    tema = repositories.buscar_tema(tema_id)
    tema.nome, tema.tipo, tema.rotulo = (nome or "").strip(), tipo, (rotulo or "").strip()
    return _validar_e_salvar_tema(tema)


def excluir_tema(tema_id):
    """Apaga um tema cadastrado por engano. Se já está no cronograma, recusa."""
    tema = repositories.buscar_tema(tema_id)
    try:
        repositories.excluir_tema(tema)
    except RegistroEmUso:
        raise ValidationError(
            f"O tema “{tema}” não pode ser excluído: já está em formações do cronograma. "
            "Troque o tema dessas formações antes."
        )
    return tema


def carregar_temas(linhas):
    """Carga inicial: cria os temas que ainda não existem. Devolve quantos foram criados."""
    criados = 0
    for linha in linhas:
        nome = (linha["nome"] or "").strip()
        if nome and not repositories.existe_tema(nome):
            cadastrar_tema(nome, linha["tipo"], linha.get("rotulo", ""))
            criados += 1
    return criados


def _validar_e_salvar_tema(tema):
    tema.clean_fields()
    try:
        return repositories.salvar_tema(tema)
    except repositories.NomeDeTemaEmUso:
        raise ValidationError(MENSAGEM_TEMA_REPETIDO)


def listar_formadores():
    return repositories.listar_formadores()


def listar_formadores_ativos():
    return repositories.listar_formadores_ativos()


def buscar_formador(formador_id):
    return repositories.buscar_formador(formador_id)


def cadastrar_formador(nome, inicio_servico, ff1=False, ff2=False, usuario_id=None, especialidade=""):
    formador = Formador(
        nome=(nome or "").strip(),
        inicio_servico=inicio_servico,
        ff1=ff1,
        ff2=ff2,
        usuario_id=usuario_id or None,
        especialidade=(especialidade or "").strip(),
    )
    return _validar_e_salvar_formador(formador)


def editar_formador(formador_id, nome, inicio_servico, ff1=False, ff2=False, usuario_id=None, especialidade=""):
    formador = repositories.buscar_formador(formador_id)
    formador.nome = (nome or "").strip()
    formador.inicio_servico = inicio_servico
    formador.ff1 = ff1
    formador.ff2 = ff2
    formador.usuario_id = usuario_id or None
    formador.especialidade = (especialidade or "").strip()
    return _validar_e_salvar_formador(formador)


def _validar_e_salvar_formador(formador):
    # O usuário vem de uma lista fechada no formulário; excluí-lo evita consultar o banco.
    formador.clean_fields(exclude=["usuario"])
    try:
        return repositories.salvar_formador(formador)
    except repositories.UsuarioJaVinculado:
        raise ValidationError({"usuario_id": MENSAGEM_USUARIO_VINCULADO})


def listar_usuarios_formadores():
    return acesso.listar_usuarios_formadores()


def buscar_formador_do_usuario(usuario_id):
    return repositories.buscar_formador_do_usuario(usuario_id)


def inativar_formador(formador_id):
    formador = repositories.buscar_formador(formador_id)
    if not formador.ativo:
        raise ValidationError(f"O formador “{formador}” já está inativo.")
    return repositories.inativar_formador(formador)


def excluir_formador(formador_id):
    """Apaga um formador cadastrado por engano. Com histórico, recusa: o caminho é inativar."""
    formador = repositories.buscar_formador(formador_id)
    try:
        repositories.excluir_formador(formador)
    except RegistroEmUso:
        raise ValidationError(
            f"O formador “{formador}” não pode ser excluído: já tem formação, troca, frente, ministério "
            "ou perseverante ligado a ele. Use Inativar."
        )
    return formador


def listar_perseverantes(ciclo_id):
    return repositories.listar_perseverantes(ciclo_id)


def listar_perseverantes_ativos(ciclo_id):
    return repositories.listar_perseverantes_ativos(ciclo_id)


def buscar_perseverante(perseverante_id):
    return repositories.buscar_perseverante(perseverante_id)


def cadastrar_perseverante(nome, ciclo_id, whatsapp="", observacoes=""):
    perseverante = Perseverante(ciclo=_buscar_ciclo_perseverante(ciclo_id))
    return _preencher_e_salvar_perseverante(perseverante, nome, whatsapp, observacoes)


def editar_perseverante(perseverante_id, nome, ciclo_id, whatsapp="", observacoes=""):
    perseverante = repositories.buscar_perseverante(perseverante_id)
    perseverante.ciclo = _buscar_ciclo_perseverante(ciclo_id)
    return _preencher_e_salvar_perseverante(perseverante, nome, whatsapp, observacoes)


def _preencher_e_salvar_perseverante(perseverante, nome, whatsapp, observacoes):
    perseverante.nome = (nome or "").strip()
    perseverante.whatsapp = (whatsapp or "").strip()
    perseverante.observacoes = (observacoes or "").strip()
    return _validar_e_salvar_perseverante(perseverante)


def inativar_perseverante(perseverante_id):
    perseverante = repositories.buscar_perseverante(perseverante_id)
    if not perseverante.ativo:
        raise ValidationError(f"O perseverante “{perseverante}” já está inativo.")
    return repositories.inativar_perseverante(perseverante)


def ativar_perseverante(perseverante_id):
    """Desfaz a inativação: o perseverante volta à lista de presença."""
    perseverante = repositories.buscar_perseverante(perseverante_id)
    if perseverante.ativo:
        raise ValidationError(f"O perseverante “{perseverante}” já está ativo.")
    return repositories.ativar_perseverante(perseverante)


def excluir_perseverante(perseverante_id):
    """Exclusão a pedido do titular (NFC002): apaga o registro de verdade.

    Diferente da inativação, que preserva o registro. Pela ressalva da NFC002,
    a exclusão remove também as presenças do perseverante.
    """
    perseverante = repositories.buscar_perseverante(perseverante_id)
    repositories.excluir_perseverante(perseverante)
    return perseverante


def _validar_e_salvar_perseverante(perseverante):
    # O ciclo já foi conferido; excluí-lo evita consultar o banco de novo.
    perseverante.clean_fields(exclude=["ciclo"])
    return repositories.salvar_perseverante(perseverante)


def _buscar_ciclo_perseverante(ciclo_id):
    if not ciclo_id:
        raise ValidationError({"ciclo_id": "Selecione um ciclo."})
    try:
        return repositories.buscar_ciclo(ciclo_id)
    except (Ciclo.DoesNotExist, TypeError, ValueError):
        raise ValidationError({"ciclo_id": "Selecione um ciclo válido."})


# ---------- Nomes para GP ----------

CAMPOS_ENCONTRO = [campo for campo, _ in ENCONTROS]


def filtro_de_encontro(valor):
    """Converte o filtro da tela ("ruah" = fez, "-ruah" = não fez) em (campo, fez). Inválido: sem filtro."""
    valor = valor or ""
    campo = valor.lstrip("-")
    if campo not in CAMPOS_ENCONTRO:
        return "", True
    return campo, not valor.startswith("-")


def listar_indicados(busca="", encontro=""):
    campo, fez = filtro_de_encontro(encontro)
    return repositories.listar_indicados(busca=(busca or "").strip(), encontro=campo, fez=fez)


def buscar_indicado(indicado_id):
    return repositories.buscar_indicado(indicado_id)


def cadastrar_indicado(nome, observacoes="", whatsapp="", **encontros):
    indicado = Indicado()
    return _preencher_e_salvar_indicado(indicado, nome, observacoes, whatsapp, encontros)


def editar_indicado(indicado_id, nome, observacoes="", whatsapp="", **encontros):
    indicado = repositories.buscar_indicado(indicado_id)
    return _preencher_e_salvar_indicado(indicado, nome, observacoes, whatsapp, encontros)


def tornar_perseverante(indicado_id, hoje):
    """Passa o nome para GP a perseverante da turma de hoje (ou da próxima aberta) e o tira da lista.

    Leva o WhatsApp; as observações do perseverante começam vazias. Sem turma para receber, levanta ValidationError.
    """
    indicado = repositories.buscar_indicado(indicado_id)
    ciclo = buscar_ciclo_padrao(hoje)
    if ciclo is None:
        raise ValidationError("Não há turma em andamento nem turma futura aberta. Cadastre a turma antes.")
    perseverante = Perseverante(nome=indicado.nome, ciclo=ciclo, whatsapp=indicado.whatsapp)
    perseverante.clean_fields(exclude=["ciclo"])
    with transaction.atomic():  # cria um e apaga o outro, ou nada muda
        repositories.salvar_perseverante(perseverante)
        repositories.excluir_indicado(indicado)
    return perseverante


def _preencher_e_salvar_indicado(indicado, nome, observacoes, whatsapp, encontros):
    indicado.nome = (nome or "").strip()
    indicado.observacoes = (observacoes or "").strip()
    indicado.whatsapp = (whatsapp or "").strip()
    for campo in CAMPOS_ENCONTRO:
        setattr(indicado, campo, bool(encontros.get(campo)))
    indicado.clean_fields()
    return repositories.salvar_indicado(indicado)


def excluir_indicado(indicado_id):
    indicado = repositories.buscar_indicado(indicado_id)
    repositories.excluir_indicado(indicado)
    return indicado

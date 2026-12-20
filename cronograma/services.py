import calendar
from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.utils import timezone

from cadastros import services as cadastros
from cadastros.models import Formador, Tema

from . import avisos, repositories, selos
from .exportacao import ExportadorTexto
from .models import Compromisso, Formacao

MENSAGEM_SEM_CICLO = "Não há turma cadastrada para esta data."
MENSAGEM_SEM_DATA = "Só formação prevista pode ficar sem data. Informe a data em que ela aconteceu."


def listar_ciclos():
    return cadastros.listar_ciclos()


def listar_temas():
    return cadastros.listar_temas()


def listar_formadores_ativos():
    return cadastros.listar_formadores_ativos()


def listar_formadores():
    return cadastros.listar_formadores()


def buscar_formador(formador_id):
    return cadastros.buscar_formador(formador_id)


def buscar_tema(tema_id):
    return cadastros.buscar_tema(tema_id)


def ciclo_do_cronograma(ciclo_id=None):
    """O ciclo escolhido na tela; sem escolha, o de hoje ou o próximo aberto (ou None)."""
    if ciclo_id:
        return cadastros.buscar_ciclo(ciclo_id)
    return cadastros.buscar_ciclo_padrao(timezone.localdate())


def ciclo_da_data(data):
    """RN002: a turma que contém a data, ou None."""
    return cadastros.buscar_ciclo_da_data(data)


def ciclo_da_formacao(formacao):
    """RN002: o ciclo não é guardado na formação, é derivado da data. Sem data, sem ciclo."""
    if formacao.data is None:
        return None
    return cadastros.buscar_ciclo_da_data(formacao.data)


def listar_formacoes_do_ciclo(ciclo):
    return repositories.listar_formacoes_do_ciclo(ciclo)


def buscar_formacao(formacao_id):
    """Formação inexistente propaga Formacao.DoesNotExist."""
    return repositories.buscar_formacao(formacao_id)


def formador_do_usuario(usuario_id):
    """O formador vinculado ao login, ou None se o login não tem vínculo."""
    return cadastros.buscar_formador_do_usuario(usuario_id)


def datas_do_formador(formador, formacoes):
    """Das formações do ciclo, as que estão com este formador."""
    return [formacao for formacao in formacoes if formacao.formador_id == formador.pk]


def agendar_formacao(data, tema_id, formador_id, descricao=""):
    """Agenda uma formação (RF006). Toda formação nasce prevista; a data pode ficar para depois."""
    formacao = Formacao(
        data=data,
        tema=_buscar_tema(tema_id),
        formador=_buscar_formador(formador_id),
        descricao=(descricao or "").strip(),
        situacao=Formacao.Situacao.PREVISTA,
    )
    return _validar_e_salvar(formacao)


def editar_formacao(formacao_id, data, tema_id, descricao=""):
    """Altera data, tema e descrição.

    Formador e situação ficam com a escalação: a troca de formador
    precisa ser registrada como fato (RN007), e não sobrescrita aqui.
    """
    formacao = repositories.buscar_formacao(formacao_id)
    formacao.data = data
    formacao.tema = _buscar_tema(tema_id)
    formacao.descricao = (descricao or "").strip()
    return _validar_e_salvar(formacao)


def excluir_formacao(formacao_id):
    """Apaga uma formação agendada por engano, com as trocas de formador dela.

    Com presença lançada, recusa: a presença é registro do perseverante. Nesse caso o caminho é cancelar.
    """
    formacao = repositories.buscar_formacao(formacao_id)
    try:
        repositories.excluir_formacao(formacao)
    except repositories.FormacaoComPresencas:
        raise ValidationError(
            f"A formação {formacao.quando} tem presenças lançadas e não pode ser excluída. "
            "Para tirá-la da cobertura e da exportação, marque como cancelada."
        )
    return formacao


def dados_para_escalacao(formacao_id, formador_id):
    """Calcula temas ministrados e carga do formador para a escalação."""
    formacao = _buscar_formacao_sem_formador(formacao_id)
    formador = _buscar_formador(formador_id)
    ciclo = ciclo_da_formacao(formacao)
    if ciclo is None:
        raise ValidationError({"data": MENSAGEM_SEM_CICLO})
    return {
        "temas_ministrados": repositories.listar_temas_ministrados_por_formador(formador.pk),
        "carga_formacoes": repositories.contar_formacoes_do_formador_no_ciclo(formador.pk, ciclo),
        "avisos": _avisos_da_escalacao(formacao, formador),
    }


def escalar_formador(formacao_id, formador_id):
    """Atribui um formador ativo somente quando a formação ainda não foi escalada.

    RN001: devolve (formação gravada, lista de avisos). Os avisos nunca impedem a gravação.
    """
    formacao = _buscar_formacao_sem_formador(formacao_id)
    formacao.formador = _buscar_formador(formador_id)
    formacao = repositories.salvar_formacao(formacao)
    return formacao, _avisos_da_escalacao(formacao, formacao.formador)


def avisos_da_formacao(formacao):
    """RN001: os avisos da escala atual, só para exibir. Sem formador, não há aviso."""
    if formacao.formador is None:
        return []
    return _avisos_da_escalacao(formacao, formacao.formador)


def _avisos_da_escalacao(formacao, formador):
    historico = repositories.listar_historico_temas_por_formador(formador.pk)
    return avisos.verificar_avisos(formacao, formador, historico)


def selos_do_seletor(formacao):
    """Selos de cada formador ativo para esta formação, antes de escolher (RN001: só avisa)."""
    formadores = listar_formadores_ativos()
    ciclo = ciclo_da_formacao(formacao)
    da_turma = listar_formacoes_do_ciclo(ciclo) if ciclo else [formacao]
    historicos = repositories.listar_historicos_de_temas([f.pk for f in formadores])
    return selos.montar_selos(formacao, formadores, da_turma, historicos)


def alterar_situacao(formacao_id, situacao):
    if situacao not in Formacao.Situacao.values:
        raise ValidationError({"situacao": "Selecione uma situação válida."})
    formacao = repositories.buscar_formacao(formacao_id)
    if formacao.data is None and situacao != Formacao.Situacao.PREVISTA:
        raise ValidationError(MENSAGEM_SEM_DATA)
    formacao.situacao = situacao
    return repositories.salvar_formacao(formacao)


def historico_temas_por_formador(formador_id):
    return repositories.listar_historico_temas_por_formador(formador_id)


def historico_formadores_por_tema(tema_id):
    return repositories.listar_historico_formadores_por_tema(tema_id)


def _buscar_formacao_sem_formador(formacao_id):
    formacao = repositories.buscar_formacao(formacao_id)
    if formacao.formador_id is not None:
        raise ValidationError("Esta formação já tem um formador.")
    return formacao


def _validar_e_salvar(formacao):
    # tema e formador já foram conferidos; excluí-los evita consultar o banco de novo.
    formacao.clean_fields(exclude=["tema", "formador"])
    if formacao.data is None and formacao.situacao != Formacao.Situacao.PREVISTA:
        raise ValidationError({"data": MENSAGEM_SEM_DATA})
    # Integridade estrutural, não regra opinativa (RN001): com data fora de turma, a
    # formação não apareceria em cronograma nenhum. Sem data, ela fica no quadro "Sem data".
    if formacao.data is not None and ciclo_da_formacao(formacao) is None:
        raise ValidationError({"data": MENSAGEM_SEM_CICLO})
    return repositories.salvar_formacao(formacao)


def _buscar_tema(tema_id):
    if not tema_id:
        return None  # O tema pode ficar em branco.
    try:
        return cadastros.buscar_tema(tema_id)
    except (Tema.DoesNotExist, TypeError, ValueError):
        raise ValidationError({"tema_id": "Selecione um tema válido."})


def _buscar_formador(formador_id):
    if not formador_id:
        return None  # Escalado depois.
    try:
        formador = cadastros.buscar_formador(formador_id)
    except (Formador.DoesNotExist, TypeError, ValueError):
        raise ValidationError({"formador_id": "Selecione um formador válido."})
    if not formador.ativo:
        raise ValidationError({"formador_id": "Este formador está inativo."})
    return formador


def classificar_cobertura(ciclo):
    """RN005: sempre calculado, nunca armazenado.

    Devolve {"nao_alocados": [...], "agendados": [...], "realizados": [...]}.
    Cancelada não cobre nada. Se um tema tem várias formações, vale a mais
    avançada: realizada > prevista.
    """
    temas = repositories.listar_temas_da_apostila()
    situacao_por_tema = {}
    for formacao in repositories.listar_formacoes_com_tema_do_ciclo(ciclo):
        if formacao.situacao == Formacao.Situacao.REALIZADA:
            situacao_por_tema[formacao.tema_id] = Formacao.Situacao.REALIZADA
        elif formacao.situacao == Formacao.Situacao.PREVISTA:
            situacao_por_tema.setdefault(formacao.tema_id, Formacao.Situacao.PREVISTA)

    cobertura = {"nao_alocados": [], "agendados": [], "realizados": []}
    for tema in temas:
        situacao = situacao_por_tema.get(tema.pk)
        if situacao == Formacao.Situacao.REALIZADA:
            cobertura["realizados"].append(tema)
        elif situacao == Formacao.Situacao.PREVISTA:
            cobertura["agendados"].append(tema)
        else:
            cobertura["nao_alocados"].append(tema)
    return cobertura


def buracos_da_turma(ciclo):
    """O que falta na escala antes de publicar (RN001: aviso, nunca bloqueio).

    Formação prevista sem formador, tema da apostila sem data, tema repetido na
    turma e formador com duas formações seguidas. Calculado na hora (RN005).
    """
    if ciclo is None:
        return []
    return avisos.encontrar_buracos(
        listar_formacoes_do_ciclo(ciclo),
        classificar_cobertura(ciclo)["nao_alocados"],
    )


def ciclo_do_mes(ano, mes):
    """A turma que cobre o mês exportado: a que tem algum dia dentro dele (ou None)."""
    primeiro = date(ano, mes, 1)
    ultimo = date(ano, mes, calendar.monthrange(ano, mes)[1])
    for ciclo in listar_ciclos():
        if ciclo.inicio <= ultimo and ciclo.fim >= primeiro:
            return ciclo
    return None


def ha_formacoes_no_mes(ano, mes):
    return bool(repositories.listar_formacoes_do_mes(ano, mes))


def mes_do_calendario(ciclo, hoje):
    """Mês que o calendário do cronograma abre: o de hoje se a turma está em andamento, senão o primeiro dela."""
    if ciclo is None or ciclo.inicio <= hoje <= ciclo.fim:
        return f"{hoje.year:04d}-{hoje.month:02d}"
    return f"{ciclo.inicio.year:04d}-{ciclo.inicio.month:02d}"


def trilha_da_apostila(ciclo):
    """[(tema, situacao)] na ordem da apostila; situacao é a chave de classificar_cobertura."""
    cobertura = classificar_cobertura(ciclo)
    situacao = {tema.pk: chave for chave, temas in cobertura.items() for tema in temas}
    return [(tema, situacao[tema.pk]) for tema in repositories.listar_temas_da_apostila()]


MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
         "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]


def mes_da_exportacao(valor=None):
    """Converte 'AAAA-MM' em (ano, mes). Vazio ou inválido: o mês de hoje."""
    try:
        ano, mes = (int(parte) for parte in (valor or "").split("-"))
        if 1 <= mes <= 12 and 1 <= ano <= 9999:
            return ano, mes
    except ValueError:
        pass
    hoje = timezone.localdate()
    return hoje.year, hoje.month


def exportar_cronograma_do_mes(ano, mes):
    """RF016: texto pronto para copiar, sem as formações canceladas."""
    formacoes = repositories.listar_formacoes_do_mes(ano, mes)
    titulo = f"{MESES[mes - 1]} de {ano}"
    if not formacoes:
        return f"Cronograma de {titulo}\n\nNenhuma formação neste mês."
    return ExportadorTexto().exportar(titulo, formacoes)


def carga_por_formador(ciclo):
    """Os formadores ativos e os inativos que realizaram formação na turma (o histórico não some)."""
    totais = repositories.contar_formacoes_por_formador(ciclo)
    carga = [
        (formador, totais.get(formador.pk, 0))
        for formador in listar_formadores()
        if formador.ativo or formador.pk in totais
    ]
    return sorted(carga, key=lambda par: (-par[1], par[0].nome))


def trocar_formador(formacao_id, formador_id):
    formacao = repositories.buscar_formacao(formacao_id)
    if formacao.formador_id is None:
        raise ValidationError("Esta formação ainda não tem formador; use a escalação.")
    novo = _buscar_formador(formador_id)
    if novo is None:
        raise ValidationError({"formador_id": "Selecione um formador válido."})
    if novo.pk == formacao.formador_id:
        raise ValidationError("O novo formador é o mesmo que já está escalado.")
    formacao = repositories.trocar_formador_da_formacao(formacao, novo, timezone.localdate())
    return formacao, _avisos_da_escalacao(formacao, novo)


def trocas_da_formacao(formacao_id):
    return repositories.listar_trocas_da_formacao(formacao_id)


def numero_de_formacoes_do_ciclo(ciclo):
    return repositories.contar_formacoes_do_ciclo(ciclo)


def numero_de_trocas_do_ciclo(ciclo):
    return repositories.contar_trocas_do_ciclo(ciclo)


# ---------- Calendário e próximas formações (tela inicial) ----------

DIAS_DA_SEMANA = [("dom", "domingo"), ("seg", "segunda-feira"), ("ter", "terça-feira"), ("qua", "quarta-feira"),
                  ("qui", "quinta-feira"), ("sex", "sexta-feira"), ("sáb", "sábado")]


def _mes_vizinho(ano, mes, passo):
    indice = ano * 12 + (mes - 1) + passo
    return indice // 12, indice % 12 + 1


def calendario_do_mes(valor_mes, hoje):
    """O mês em semanas de domingo a sábado, cada dia com as formações dele.

    valor_mes: 'AAAA-MM' vindo da tela; vazio ou inválido abre o mês de hoje.
    """
    ano, mes = mes_da_exportacao(valor_mes) if valor_mes else (hoje.year, hoje.month)
    semanas = calendar.Calendar(firstweekday=6).monthdatescalendar(ano, mes)
    # Sempre 6 semanas: a altura do calendário não muda de um mês para outro.
    while len(semanas) < 6:
        semanas.append([dia + timedelta(days=7) for dia in semanas[-1]])
    formacoes = repositories.listar_formacoes_entre(semanas[0][0], semanas[-1][-1])
    compromissos = repositories.listar_compromissos_entre(semanas[0][0], semanas[-1][-1])
    por_dia = {}
    for formacao in formacoes:
        por_dia.setdefault(formacao.data, []).append(formacao)
    trechos_por_dia = _trechos_por_dia(compromissos, semanas[0][0], semanas[-1][-1])

    anterior, proximo = _mes_vizinho(ano, mes, -1), _mes_vizinho(ano, mes, 1)
    return {
        "titulo": f"{MESES[mes - 1]} de {ano}",
        "ano": ano,
        "mes": f"{mes:02d}",
        "meses": [(f"{numero:02d}", nome[:3]) for numero, nome in enumerate(MESES, start=1)],
        "do_mes_atual": (ano, mes) == (hoje.year, hoje.month),
        "hoje": f"{hoje:%Y-%m}",
        "anterior": {"valor": f"{anterior[0]:04d}-{anterior[1]:02d}", "nome": f"{MESES[anterior[1] - 1]} de {anterior[0]}"},
        "proximo": {"valor": f"{proximo[0]:04d}-{proximo[1]:02d}", "nome": f"{MESES[proximo[1] - 1]} de {proximo[0]}"},
        "dias_da_semana": DIAS_DA_SEMANA,
        "semanas": [
            [
                {
                    "data": dia,
                    "do_mes": dia.month == mes,
                    "hoje": dia == hoje,
                    "formacoes": por_dia.get(dia, []),
                    "compromissos": trechos_por_dia.get(dia, []),
                }
                for dia in semana
            ]
            for semana in semanas
        ],
        # Só as do mês exibido ganham cartão: os dias de borda (outro mês) também abrem o deles.
        "formacoes": formacoes,
        "compromissos": compromissos,
    }


def _trechos_por_dia(compromissos, primeiro, ultimo):
    """{dia: [trecho]}: o compromisso de vários dias aparece em cada dia do período, como uma faixa.

    Cada trecho diz se a faixa começa ou termina naquele dia e se o título aparece: no
    primeiro dia e em cada domingo, onde a faixa recomeça na linha da semana seguinte
    (a janela do calendário também começa num domingo).
    Os de vários dias vêm antes no dia, para as faixas tenderem a ficar na mesma altura.
    """
    trechos = {}
    ordem = sorted(compromissos, key=lambda c: (not c.varios_dias, c.inicio, -c.ultimo_dia.toordinal(), c.pk))
    for compromisso in ordem:
        dia = max(compromisso.inicio, primeiro)
        while dia <= min(compromisso.ultimo_dia, ultimo):
            trechos.setdefault(dia, []).append(
                {
                    "compromisso": compromisso,
                    "comeca": dia == compromisso.inicio,
                    "termina": dia == compromisso.ultimo_dia,
                    "titulo": dia == compromisso.inicio or dia.weekday() == 6,
                }
            )
            dia += timedelta(days=1)
    return trechos


def proximas_formacoes(hoje, limite=6):
    """As próximas formações previstas a partir de hoje, com quantos dias faltam (calculado, RN006)."""
    return [(formacao, (formacao.data - hoje).days) for formacao in repositories.listar_proximas_previstas(hoje, limite)]


# ---------- Outros compromissos (frentes da igreja, feriados) ----------


def _periodo(inicio, fim):
    """Confere o período e devolve (inicio, fim). Fim igual ao início vira vazio: um dia só."""
    if fim and not inicio:
        raise ValidationError({"inicio": "Informe a data inicial."})
    if fim and fim < inicio:
        raise ValidationError({"fim": "A data final não pode ser antes da inicial."})
    return inicio, (fim if fim != inicio else None)


def agendar_compromisso(descricao, inicio, fim, horario, local, etiqueta):
    inicio, fim = _periodo(inicio, fim)
    compromisso = Compromisso(
        descricao=(descricao or "").strip(),
        inicio=inicio,
        fim=fim,
        horario=horario,
        local=(local or "").strip(),
        etiqueta=etiqueta,
    )
    return repositories.salvar_compromisso(compromisso)


def buscar_compromisso(compromisso_id):
    """Compromisso inexistente propaga Compromisso.DoesNotExist."""
    return repositories.buscar_compromisso(compromisso_id)


def editar_compromisso(compromisso_id, descricao, inicio, fim, horario, local, etiqueta):
    inicio, fim = _periodo(inicio, fim)
    compromisso = repositories.buscar_compromisso(compromisso_id)
    compromisso.descricao = (descricao or "").strip()
    compromisso.inicio = inicio
    compromisso.fim = fim
    compromisso.horario = horario
    compromisso.local = (local or "").strip()
    compromisso.etiqueta = etiqueta
    return repositories.salvar_compromisso(compromisso)


def excluir_compromisso(compromisso_id):
    compromisso = repositories.buscar_compromisso(compromisso_id)
    repositories.excluir_compromisso(compromisso)
    return compromisso


def itens_da_lista(ciclo):
    """Formações da turma e os compromissos que cruzam as datas dela, juntos pela data (ou início)."""
    formacoes = listar_formacoes_do_ciclo(ciclo)
    compromissos = repositories.listar_compromissos_entre(ciclo.inicio, ciclo.fim)
    return sorted(formacoes + compromissos, key=data_do_item)


def data_do_item(item):
    """A data que ordena a lista: a da formação ou o início do compromisso."""
    return item.data if item.tipo == "formacao" else item.inicio


def pendentes_sem_data():
    """Formações e compromissos ainda sem data, para o quadro "Sem data" (de todas as turmas)."""
    return repositories.listar_formacoes_sem_data() + repositories.listar_compromissos_sem_data()

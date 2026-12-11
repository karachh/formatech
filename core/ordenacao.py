"""Ordenação das tabelas pelo título da coluna (?ordem=nome, ?ordem=-nome).

É apresentação, não regra de negócio: a lista já vem pronta do serviço e só muda de ordem.
"""
import unicodedata
from datetime import date, datetime


def _chave_texto(valor):
    # "Álvaro" fica entre os "A", e maiúscula/minúscula não separa os nomes.
    sem_acento = unicodedata.normalize("NFKD", valor).encode("ascii", "ignore").decode()
    return sem_acento.casefold()


def _chave(valor):
    """Valores comparáveis entre si; vazio vira None e vai para o fim."""
    if valor is None or valor == "":
        return None
    if isinstance(valor, str):
        return _chave_texto(valor)
    if isinstance(valor, bool):
        # Sim/não: o primeiro toque traz quem marcou "sim" para o topo.
        return 0 if valor else 1
    if isinstance(valor, (bool, int, float, date, datetime)):
        return valor
    return _chave_texto(str(valor))


def ordenar(itens, pedido, colunas, padrao=None):
    """Ordena `itens` pela coluna pedida.

    colunas: {nome_da_coluna: função(item) -> valor}. pedido: "nome" ou "-nome".
    Pedido desconhecido cai no `padrao` (ou deixa a lista como veio, se não houver).
    Devolve (lista_ordenada, ordem_aplicada).
    """
    itens = list(itens)
    pedido = pedido or padrao or ""
    decrescente = pedido.startswith("-")
    coluna = pedido.lstrip("-")
    if coluna not in colunas:
        if padrao and pedido != padrao:
            return ordenar(itens, padrao, colunas)
        return itens, ""

    extrair = colunas[coluna]
    preenchidos = [(_chave(extrair(item)), item) for item in itens]
    vazios = [item for chave, item in preenchidos if chave is None]
    cheios = [(chave, item) for chave, item in preenchidos if chave is not None]
    cheios.sort(key=lambda par: par[0], reverse=decrescente)
    # Vazios sempre no fim, nas duas direções: "—" no topo não ajuda ninguém.
    return [item for _, item in cheios] + vazios, ("-" if decrescente else "") + coluna

from django.db import IntegrityError, transaction


def gravar(funcao, excecoes):
    """Roda `funcao` e troca a violação de cada restrição de `excecoes` ({nome: exceção}) pela exceção dela."""
    try:
        # O atomic() isola a falha: sem ele, a transação de quem chamou fica inutilizável.
        with transaction.atomic():
            return funcao()
    except IntegrityError as erro:
        # O psycopg informa qual restrição recusou a gravação.
        restricao = getattr(getattr(erro.__cause__, "diag", None), "constraint_name", None)
        if restricao in excecoes:
            raise excecoes[restricao] from erro
        raise


def salvar(objeto, restricao, excecao):
    """Grava e troca a violação de `restricao` por `excecao`; outros erros sobem como vieram."""
    gravar(objeto.save, {restricao: excecao})
    return objeto

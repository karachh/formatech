from django.db import IntegrityError, transaction


def salvar(objeto, restricao, excecao):
    """Grava e troca a violação de `restricao` por `excecao`; outros erros sobem como vieram."""
    try:
        # O atomic() isola a falha: sem ele, a transação de quem chamou fica inutilizável.
        with transaction.atomic():
            objeto.save()
    except IntegrityError as erro:
        # O psycopg informa qual restrição recusou a gravação.
        if getattr(getattr(erro.__cause__, "diag", None), "constraint_name", None) == restricao:
            raise excecao from erro
        raise
    return objeto

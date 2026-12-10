from django.db import IntegrityError, transaction

from .models import Ciclo, Formador, Perseverante, Tema


class PeriodoOcupado(Exception):
    """O banco recusou o ciclo pela EXCLUDE ciclo_sem_sobreposicao (RN002)."""


class NomeDeTemaEmUso(Exception):
    """O banco recusou o tema pela UNIQUE tema_nome_unico."""


class UsuarioJaVinculado(Exception):
    """O banco recusou o formador pela UNIQUE formador_usuario_unico."""


def _salvar(objeto, restricao, excecao):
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


def listar_ciclos():
    return list(Ciclo.objects.order_by("-inicio"))


def buscar_ciclo(ciclo_id):
    """Levanta Ciclo.DoesNotExist se o id não existir."""
    return Ciclo.objects.get(pk=ciclo_id)


def buscar_ciclo_da_data(data):
    """O ciclo cujo período contém a data, ou None. Ciclos não se sobrepõem (RN002)."""
    return Ciclo.objects.filter(inicio__lte=data, fim__gte=data).first()


def salvar_ciclo(ciclo):
    return _salvar(ciclo, "ciclo_sem_sobreposicao", PeriodoOcupado)


def listar_temas():
    return list(Tema.objects.order_by("nome"))


def buscar_tema(tema_id):
    """Levanta Tema.DoesNotExist se o id não existir."""
    return Tema.objects.get(pk=tema_id)


def existe_tema(nome):
    return Tema.objects.filter(nome=nome).exists()


def salvar_tema(tema):
    return _salvar(tema, "tema_nome_unico", NomeDeTemaEmUso)


def listar_formadores():
    return list(Formador.objects.select_related("usuario").order_by("nome"))


def buscar_formador(formador_id):
    """Levanta Formador.DoesNotExist se o id não existir."""
    return Formador.objects.get(pk=formador_id)


def listar_formadores_ativos():
    return list(Formador.objects.filter(ativo=True).order_by("nome"))


def salvar_formador(formador):
    return _salvar(formador, "formador_usuario_unico", UsuarioJaVinculado)


def buscar_formador_do_usuario(usuario_id):
    """O formador vinculado ao login, ou None."""
    return Formador.objects.filter(usuario_id=usuario_id).first()


def inativar_formador(formador):
    formador.ativo = False
    formador.save()
    return formador


def listar_perseverantes(ciclo_id):
    return list(Perseverante.objects.filter(ciclo_id=ciclo_id).order_by("nome"))


def listar_perseverantes_ativos(ciclo_id):
    return list(Perseverante.objects.filter(ciclo_id=ciclo_id, ativo=True).order_by("nome"))


def buscar_perseverante(perseverante_id):
    """Levanta Perseverante.DoesNotExist se o id não existir."""
    return Perseverante.objects.get(pk=perseverante_id)


def salvar_perseverante(perseverante):
    perseverante.save()
    return perseverante


def inativar_perseverante(perseverante):
    perseverante.ativo = False
    perseverante.save()
    return perseverante


def excluir_perseverante(perseverante):
    perseverante.delete()

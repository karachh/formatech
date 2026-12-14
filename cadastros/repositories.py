from django.db.models import ProtectedError

from core.repositories import excluir, salvar

from .models import Ciclo, Formador, Indicado, Perseverante, Tema


class PeriodoOcupado(Exception):
    """O banco recusou o ciclo pela EXCLUDE ciclo_sem_sobreposicao (RN002)."""


class NomeDeTemaEmUso(Exception):
    """O banco recusou o tema pela UNIQUE tema_nome_unico."""


class TurmaComVinculos(Exception):
    """O banco recusou apagar a turma: um perseverante ainda aponta para ela (PROTECT)."""


class UsuarioJaVinculado(Exception):
    """O banco recusou o formador pela UNIQUE formador_usuario_unico."""


def listar_ciclos():
    return list(Ciclo.objects.order_by("-inicio"))


def buscar_ciclo(ciclo_id):
    """Levanta Ciclo.DoesNotExist se o id não existir."""
    return Ciclo.objects.get(pk=ciclo_id)


def buscar_ciclo_da_data(data):
    """O ciclo cujo período contém a data, ou None. Ciclos não se sobrepõem (RN002)."""
    return Ciclo.objects.filter(inicio__lte=data, fim__gte=data).first()


def buscar_proximo_ciclo_aberto(data):
    """A turma aberta que começa depois da data mais cedo, ou None."""
    return Ciclo.objects.filter(situacao=Ciclo.Situacao.ABERTO, inicio__gt=data).order_by("inicio").first()


def salvar_ciclo(ciclo):
    return salvar(ciclo, "ciclo_sem_sobreposicao", PeriodoOcupado)


def excluir_ciclo(ciclo):
    # A contagem do serviço vem antes; se um perseverante entrar no meio, o PROTECT recusa.
    try:
        ciclo.delete()
    except ProtectedError as erro:
        raise TurmaComVinculos from erro


def contar_perseverantes(ciclo_id):
    return Perseverante.objects.filter(ciclo_id=ciclo_id).count()


def listar_temas():
    return list(Tema.objects.order_by("nome"))


def buscar_tema(tema_id):
    """Levanta Tema.DoesNotExist se o id não existir."""
    return Tema.objects.get(pk=tema_id)


def existe_tema(nome):
    return Tema.objects.filter(nome=nome).exists()


def salvar_tema(tema):
    return salvar(tema, "tema_nome_unico", NomeDeTemaEmUso)


def listar_formadores():
    return list(Formador.objects.select_related("usuario").order_by("nome"))


def buscar_formador(formador_id):
    """Levanta Formador.DoesNotExist se o id não existir."""
    return Formador.objects.get(pk=formador_id)


def listar_formadores_ativos():
    return list(Formador.objects.filter(ativo=True).order_by("nome"))


def salvar_formador(formador):
    return salvar(formador, "formador_usuario_unico", UsuarioJaVinculado)


def buscar_formador_do_usuario(usuario_id):
    """O formador vinculado ao login, ou None."""
    return Formador.objects.filter(usuario_id=usuario_id).first()


def excluir_tema(tema):
    excluir(tema)


def excluir_formador(formador):
    excluir(formador)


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


def ativar_perseverante(perseverante):
    perseverante.ativo = True
    perseverante.save()
    return perseverante


def excluir_perseverante(perseverante):
    perseverante.delete()


def listar_indicados(busca="", encontro="", fez=True):
    """Nomes para GP, filtrados pelo nome e por um encontro feito (ou não feito)."""
    consulta = Indicado.objects.all()
    if busca:
        consulta = consulta.filter(nome__icontains=busca)
    if encontro:
        consulta = consulta.filter(**{encontro: fez})
    return list(consulta.order_by("nome"))


def buscar_indicado(indicado_id):
    """Levanta Indicado.DoesNotExist se o id não existir."""
    return Indicado.objects.get(pk=indicado_id)


def salvar_indicado(indicado):
    indicado.save()
    return indicado


def excluir_indicado(indicado):
    indicado.delete()

"""Avisos de qualidade da escala (RN001).

Padrão Strategy: cada regra é uma classe com o mesmo método `verificar`, e o
serviço roda todas da lista REGRAS sem saber qual é qual. Para criar um aviso
novo, basta escrever outra classe e colocá-la em REGRAS.

RN001: aviso nunca bloqueia. As regras não lançam exceção nem consultam o
banco: recebem os dados prontos do serviço e só devolvem avisos.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Aviso:
    codigo: str
    mensagem: str


class RegraDeAviso:
    """Interface das regras. Cada regra tem um código próprio."""

    codigo = ""

    def verificar(self, formacao, formador, historico):
        """historico: formações realizadas pelo formador, da mais recente para a mais antiga.

        Devolve um Aviso, ou None quando a regra não se aplica.
        """
        raise NotImplementedError


class FormadorJaMinistrouTema(RegraDeAviso):
    codigo = "formador_ja_ministrou_tema"

    def verificar(self, formacao, formador, historico):
        if formacao.tema_id is None:
            return None
        for anterior in historico:
            if anterior.tema_id == formacao.tema_id:
                # O histórico vem do mais recente para o mais antigo: a primeira é a última vez.
                return Aviso(
                    self.codigo,
                    f"{formador.nome} já ministrou “{formacao.tema.nome}” em {anterior.data:%d/%m/%Y}.",
                )
        return None


REGRAS = [FormadorJaMinistrouTema()]


def verificar_avisos(formacao, formador, historico):
    avisos = (regra.verificar(formacao, formador, historico) for regra in REGRAS)
    return [aviso for aviso in avisos if aviso is not None]


# ---------- Buracos da escala (antes de publicar) ----------
#
# Também são avisos (RN001): mostram o que falta na escala da turma, mas não
# impedem agendar, salvar nem exportar. Funções puras: recebem as formações e
# os temas já buscados pelo serviço e não consultam o banco (NFM001).

SEM_FORMADOR = "sem_formador"
TEMA_SEM_DATA = "tema_sem_data"
TEMA_REPETIDO = "tema_repetido"
FORMADOR_SEGUIDO = "formador_seguido"


@dataclass(frozen=True)
class Buraco(Aviso):
    """Um Aviso que aponta o que resolver: a formação ou o tema envolvido."""

    formacao: object = None
    tema: object = None


def _quando(formacao):
    return f"{formacao.data:%d/%m}"


def encontrar_buracos(formacoes, temas_sem_data):
    """formacoes: as da turma, em ordem de data. temas_sem_data: os "não alocados" da cobertura.

    Formações canceladas não contam: não acontecem, então não têm buraco.
    """
    ativas = [f for f in formacoes if f.situacao != "cancelada"]
    buracos = []

    for formacao in ativas:
        if formacao.situacao == "prevista" and formacao.formador_id is None:
            buracos.append(Buraco(
                SEM_FORMADOR, f"{_quando(formacao)} · {formacao.titulo}: sem formador.", formacao=formacao,
            ))

    for tema in temas_sem_data:
        buracos.append(Buraco(TEMA_SEM_DATA, f"“{tema.nome}” (apostila) ainda não tem data.", tema=tema))

    vistas = {}
    for formacao in ativas:
        tema = formacao.tema
        if tema is None or tema.tipo != "apostila":
            continue
        if tema.pk in vistas:
            buracos.append(Buraco(
                TEMA_REPETIDO,
                f"“{tema.nome}” aparece de novo em {_quando(formacao)} (já está em {_quando(vistas[tema.pk])}).",
                formacao=formacao, tema=tema,
            ))
        else:
            vistas[tema.pk] = formacao

    for anterior, formacao in zip(ativas, ativas[1:]):
        if formacao.formador_id is not None and formacao.formador_id == anterior.formador_id:
            buracos.append(Buraco(
                FORMADOR_SEGUIDO,
                f"{formacao.formador.nome} dá duas formações seguidas ({_quando(anterior)} e {_quando(formacao)}).",
                formacao=formacao,
            ))
    return buracos

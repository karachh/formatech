from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower

from cadastros.models import Ciclo, Formador, Perseverante
from core.models import RegistroBase

MENSAGEM_FRENTE_REPETIDA = "Já existe uma frente com esse nome."
MENSAGEM_FRENTE_JA_ATRIBUIDA = "Este formador já está nesta frente nesta turma."
MENSAGEM_DOIS_RESPONSAVEIS = "Este perseverante já tem um responsável."
MENSAGEM_FIM_ANTES_DO_INICIO = "O fim do acompanhamento não pode ser antes do início."
MENSAGEM_MINISTERIO_REPETIDO = "Já existe um ministério com esse nome."
MENSAGEM_MINISTERIO_JA_ATRIBUIDO = "Este formador já está neste ministério nesta turma."


class Frente(RegistroBase):
    """Área de serviço da perseverança (ex.: Ruah). Herda criado_em/atualizado_em (RN008)."""

    nome = models.CharField(max_length=100)
    descricao = models.CharField("descrição", max_length=200, blank=True)
    ativa = models.BooleanField(default=True)

    class Meta:
        constraints = [
            # Sem diferença entre maiúsculas e minúsculas: "Ruah" e "ruah" são a mesma frente.
            models.UniqueConstraint(
                Lower("nome"), name="frente_nome_unico", violation_error_message=MENSAGEM_FRENTE_REPETIDA
            ),
        ]

    def __str__(self):
        return self.nome


class AtribuicaoFrente(RegistroBase):
    """Um formador atua numa frente durante uma turma (RN008). Muitos-para-muitos, sem líder."""

    formador = models.ForeignKey(Formador, on_delete=models.PROTECT)
    frente = models.ForeignKey(Frente, on_delete=models.PROTECT)
    # A divisão é refeita a cada turma: apagar a turma apaga a divisão dela.
    ciclo = models.ForeignKey(Ciclo, verbose_name="turma", on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["formador", "frente", "ciclo"],
                name="atribuicao_frente_unica",
                violation_error_message=MENSAGEM_FRENTE_JA_ATRIBUIDA,
            ),
        ]

    def __str__(self):
        return f"{self.formador} em {self.frente} ({self.ciclo})"


class Ministerio(RegistroBase):
    """Ministério do grupo de oração (ex.: Intercessão). Herda criado_em/atualizado_em (RN008)."""

    nome = models.CharField(max_length=100)
    descricao = models.CharField("descrição", max_length=200, blank=True)
    ativo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "ministério"
        constraints = [
            models.UniqueConstraint(
                Lower("nome"), name="ministerio_nome_unico", violation_error_message=MENSAGEM_MINISTERIO_REPETIDO
            ),
        ]

    def __str__(self):
        return self.nome


class AtribuicaoMinisterio(RegistroBase):
    """Um formador responde por um ministério durante uma turma (RN008). Como nas frentes: por turma."""

    formador = models.ForeignKey(Formador, on_delete=models.PROTECT)
    ministerio = models.ForeignKey(Ministerio, verbose_name="ministério", on_delete=models.PROTECT)
    ciclo = models.ForeignKey(Ciclo, verbose_name="turma", on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["formador", "ministerio", "ciclo"],
                name="atribuicao_ministerio_unica",
                violation_error_message=MENSAGEM_MINISTERIO_JA_ATRIBUIDO,
            ),
        ]

    def __str__(self):
        return f"{self.formador} em {self.ministerio} ({self.ciclo})"


class Acompanhamento(RegistroBase):
    """O formador responsável por um perseverante, de `inicio` a `fim` (RN008).

    Trocar o responsável fecha este registro e abre outro (RN007: fato, não sobrescrita).
    `fim` vazio quer dizer que o acompanhamento está aberto.
    """

    # NFC002: excluir o perseverante a pedido dele apaga também os acompanhamentos.
    perseverante = models.ForeignKey(Perseverante, on_delete=models.CASCADE)
    formador = models.ForeignKey(Formador, on_delete=models.PROTECT)
    inicio = models.DateField("início")
    fim = models.DateField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(fim__isnull=True) | Q(fim__gte=F("inicio")),
                name="acompanhamento_fim_depois_inicio",
                violation_error_message=MENSAGEM_FIM_ANTES_DO_INICIO,
            ),
            # RN009: no máximo um acompanhamento aberto por perseverante.
            models.UniqueConstraint(
                fields=["perseverante"],
                condition=Q(fim__isnull=True),
                name="acompanhamento_aberto_unico",
                violation_error_message=MENSAGEM_DOIS_RESPONSAVEIS,
            ),
        ]

    def __str__(self):
        return f"{self.formador} acompanha {self.perseverante}"

    @property
    def aberto(self):
        return self.fim is None

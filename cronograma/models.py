from django.db import models
from django.db.models import Q

from cadastros.models import Formador, Tema
from core.models import RegistroBase


class Formacao(RegistroBase):
    """O encontro: a entidade central do sistema.

    Não tem campo de ciclo: o ciclo é derivado da data (RN002). Guardar os dois
    criaria duas versões da mesma verdade.
    """

    class Situacao(models.TextChoices):
        PREVISTA = "prevista", "Prevista"
        REALIZADA = "realizada", "Realizada"
        CANCELADA = "cancelada", "Cancelada"

    tipo = "formacao"  # Não é campo: separa formação de compromisso nas telas que juntam os dois.

    # Sem data: ainda a planejar. Fica fora de turma (RN002) até ganhar uma.
    data = models.DateField(null=True, blank=True)
    # O tema pode ficar em branco. PROTECT impede apagar um tema já usado.
    tema = models.ForeignKey(Tema, on_delete=models.PROTECT, null=True, blank=True)
    # Opcional: a formação pode ser agendada e o formador escalado depois.
    formador = models.ForeignKey(Formador, on_delete=models.PROTECT, null=True, blank=True)
    situacao = models.CharField("situação", max_length=10, choices=Situacao, default=Situacao.PREVISTA)
    descricao = models.CharField("descrição", max_length=200, blank=True)

    class Meta:
        constraints = [
            # choices só vale nos formulários; o CHECK impede outro valor gravado por fora.
            models.CheckConstraint(
                condition=Q(situacao__in=["prevista", "realizada", "cancelada"]),
                name="formacao_situacao_valida",
            ),
            # Realizada ou cancelada já tem dia: sem data, ficaria no histórico sem quando.
            models.CheckConstraint(
                condition=Q(data__isnull=False) | Q(situacao="prevista"),
                name="formacao_sem_data_so_prevista",
            ),
        ]

    @property
    def titulo(self):
        """O que a tela mostra no lugar do tema.

        Encontro sem tema da apostila (oração, dinâmica) é identificado pela
        descrição. Calculado, não armazenado (RN006).
        """
        if self.tema:
            return self.tema.nome
        return self.descricao or "Sem tema"

    @property
    def quando(self):
        return _quando(self.data)

    def __str__(self):
        return f"{_data_curta(self.data)} · {self.titulo}"


def _data_curta(data):
    return f"{data:%d/%m/%Y}" if data else "Sem data"


def _quando(data):
    """Para mensagens: "de 06/03/2027" ou "sem data"."""
    return f"de {data:%d/%m/%Y}" if data else "sem data"


class Compromisso(RegistroBase):
    """Outro compromisso no calendário (frentes da igreja, feriados): não é formação.

    Fica em tabela própria para cobertura, carga, escala e exportação nem o enxergarem.
    """

    class Etiqueta(models.TextChoices):
        RCC = "rcc", "RCC"
        FOGO = "fogo", "Fogo"
        PAROQUIA = "paroquia", "Paróquia"
        CIVIL = "civil", "Civil"
        MINISTERIO = "ministerio", "Ministério"

    tipo = "compromisso"

    descricao = models.CharField("descrição", max_length=200)
    inicio = models.DateField("data inicial", null=True, blank=True)
    # Vazio: o compromisso dura um dia só. Não copia o início (RN006).
    fim = models.DateField("data final", null=True, blank=True)
    horario = models.TimeField("horário", null=True, blank=True)
    local = models.CharField(max_length=200, blank=True)
    etiqueta = models.CharField(max_length=10, choices=Etiqueta)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(etiqueta__in=["rcc", "fogo", "paroquia", "civil", "ministerio"]),
                name="compromisso_etiqueta_valida",
            ),
            models.CheckConstraint(condition=~Q(descricao=""), name="compromisso_descricao_preenchida"),
            models.CheckConstraint(
                condition=Q(fim__isnull=True) | Q(inicio__isnull=False, fim__gte=models.F("inicio")),
                name="compromisso_fim_depois_do_inicio",
            ),
        ]

    @property
    def titulo(self):
        return self.descricao

    @property
    def ultimo_dia(self):
        """O último dia do período: a data final ou, sem ela, o próprio início."""
        return self.fim or self.inicio

    @property
    def varios_dias(self):
        return bool(self.fim and self.fim > self.inicio)

    @property
    def periodo(self):
        """ "06/03/2027", "06/03/2027 a 08/03/2027" ou "Sem data"."""
        if self.varios_dias:
            return f"{self.inicio:%d/%m/%Y} a {self.fim:%d/%m/%Y}"
        return _data_curta(self.inicio)

    @property
    def quando(self):
        return f"de {self.periodo}" if self.inicio else "sem data"

    def __str__(self):
        return f"{_data_curta(self.inicio)} · {self.descricao}"


class TrocaFormador(RegistroBase):
    formacao = models.ForeignKey(Formacao, on_delete=models.PROTECT)
    formador_anterior = models.ForeignKey(Formador, on_delete=models.PROTECT, related_name="+")
    formador_novo = models.ForeignKey(Formador, on_delete=models.PROTECT, related_name="+")
    data = models.DateField("data da troca")

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~Q(formador_anterior=models.F("formador_novo")),
                name="troca_formadores_diferentes",
            ),
        ]

    def __str__(self):
        return f"{self.formacao} · {self.formador_anterior} → {self.formador_novo}"

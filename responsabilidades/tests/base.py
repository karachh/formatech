"""Dados comuns aos testes do módulo."""
from datetime import date

from cadastros.models import Ciclo, Formador, Perseverante
from responsabilidades.models import Frente

HOJE = date(2026, 6, 1)


class ComTurma:
    """Uma turma aberta com dois formadores, três perseverantes e duas frentes."""

    def setUp(self):
        super().setUp()
        self.turma = Ciclo.objects.create(nome="2026", inicio=date(2026, 2, 1), fim=date(2026, 12, 15))
        self.outra_turma = Ciclo.objects.create(nome="2027", inicio=date(2027, 2, 1), fim=date(2027, 12, 15))
        self.marina = Formador.objects.create(nome="Marina", inicio_servico=date(2020, 1, 1))
        self.joao = Formador.objects.create(nome="João", inicio_servico=date(2021, 1, 1))
        self.ana = Perseverante.objects.create(nome="Ana", ciclo=self.turma)
        self.bia = Perseverante.objects.create(nome="Bia", ciclo=self.turma)
        self.caio = Perseverante.objects.create(nome="Caio", ciclo=self.turma)
        self.ruah = Frente.objects.create(nome="Ruah")
        self.servos = Frente.objects.create(nome="Formação de servos")

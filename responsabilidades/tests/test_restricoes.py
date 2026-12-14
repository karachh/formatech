"""As restrições do banco (Meta.constraints) valem mesmo gravando por fora do serviço."""
from datetime import date

from django.db import IntegrityError, transaction
from django.test import TestCase

from responsabilidades.models import Acompanhamento, AtribuicaoFrente, Frente
from responsabilidades.tests.base import ComTurma


class RestricoesTests(ComTurma, TestCase):
    def assertRecusa(self, restricao, criar):
        with self.assertRaises(IntegrityError) as contexto, transaction.atomic():
            criar()
        self.assertEqual(contexto.exception.__cause__.diag.constraint_name, restricao)

    def test_herda_registro_base(self):  # RN008
        frente = Frente.objects.create(nome="Nova")
        self.assertIsNotNone(frente.criado_em)
        self.assertIsNotNone(frente.atualizado_em)

    def test_nome_da_frente_unico_sem_diferenciar_maiusculas(self):
        self.assertRecusa("frente_nome_unico", lambda: Frente.objects.create(nome="RUAH"))

    def test_formador_uma_vez_por_frente_e_turma(self):
        AtribuicaoFrente.objects.create(formador=self.marina, frente=self.ruah, ciclo=self.turma)
        AtribuicaoFrente.objects.create(formador=self.marina, frente=self.ruah, ciclo=self.outra_turma)
        AtribuicaoFrente.objects.create(formador=self.joao, frente=self.ruah, ciclo=self.turma)
        self.assertRecusa(
            "atribuicao_frente_unica",
            lambda: AtribuicaoFrente.objects.create(formador=self.marina, frente=self.ruah, ciclo=self.turma),
        )

    def test_um_acompanhamento_aberto_por_perseverante(self):  # RN009
        Acompanhamento.objects.create(perseverante=self.ana, formador=self.marina, inicio=date(2026, 2, 1),
                                      fim=date(2026, 3, 1))
        Acompanhamento.objects.create(perseverante=self.ana, formador=self.joao, inicio=date(2026, 3, 1))
        self.assertRecusa(
            "acompanhamento_aberto_unico",
            lambda: Acompanhamento.objects.create(perseverante=self.ana, formador=self.marina, inicio=date(2026, 4, 1)),
        )

    def test_fim_nao_pode_ser_antes_do_inicio(self):
        Acompanhamento.objects.create(perseverante=self.bia, formador=self.marina, inicio=date(2026, 3, 1),
                                      fim=date(2026, 3, 1))
        self.assertRecusa(
            "acompanhamento_fim_depois_inicio",
            lambda: Acompanhamento.objects.create(perseverante=self.ana, formador=self.marina,
                                                  inicio=date(2026, 3, 1), fim=date(2026, 2, 28)),
        )

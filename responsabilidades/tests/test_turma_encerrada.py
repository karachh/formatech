"""Turma encerrada é só consulta: as gravações recusam e as consultas continuam."""
from django.core.exceptions import ValidationError
from django.test import TestCase

from cadastros import services as cadastros
from responsabilidades import services
from responsabilidades.tests.base import HOJE, ComTurma


class TurmaEncerradaTests(ComTurma, TestCase):
    def setUp(self):
        super().setUp()
        services.definir_frentes_do_formador(self.marina.pk, self.turma.pk, [self.ruah.pk])
        self.resultado = services.atribuir_perseverantes(self.marina.pk, [self.ana.pk], HOJE)
        cadastros.encerrar_ciclo(self.turma.pk)

    def test_gravacoes_recusam(self):
        tentativas = [
            lambda: services.atribuir_perseverantes(self.joao.pk, [self.bia.pk], HOJE),
            lambda: services.remover_responsavel([self.ana.pk], HOJE),
            lambda: services.restaurar_responsaveis(self.resultado.anteriores, HOJE),
            lambda: services.definir_frentes_do_formador(self.marina.pk, self.turma.pk, []),
        ]
        for tentativa in tentativas:
            with self.subTest(tentativa=tentativa), self.assertRaisesMessage(ValidationError, "Turma encerrada"):
                tentativa()
        self.assertEqual(services.responsavel_do_perseverante(self.ana.pk), self.marina)

    def test_consultas_continuam(self):
        self.assertEqual(services.frentes_do_formador(self.marina.pk, self.turma.pk), [self.ruah])
        self.assertEqual(services.perseverantes_do_formador(self.marina.pk, self.turma.pk), [self.ana])
        self.assertEqual(len(services.historico_do_perseverante(self.ana.pk)), 1)
        dados = services.responsabilidades_do_ciclo(self.turma.pk, HOJE)
        self.assertFalse(dados["editavel"])
        self.assertEqual(dados["sem_responsavel"], [self.bia, self.caio])

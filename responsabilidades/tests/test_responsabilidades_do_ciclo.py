"""A visão geral da turma, com os avisos da RN010."""
from django.core.exceptions import ValidationError
from django.test import TestCase

from responsabilidades import services
from responsabilidades.tests.base import HOJE, ComTurma


class ResponsabilidadesDoCicloTests(ComTurma, TestCase):
    def test_monta_a_visao_e_os_avisos(self):
        services.definir_frentes_do_formador(self.marina.pk, self.turma.pk, [self.ruah.pk])
        services.atribuir_perseverantes(self.marina.pk, [self.ana.pk, self.bia.pk], HOJE)
        dados = services.responsabilidades_do_ciclo(self.turma.pk, HOJE)

        self.assertEqual(dados["ciclo"], self.turma)
        self.assertTrue(dados["editavel"])
        self.assertEqual(
            [(l["formador"], l["frentes"], l["perseverantes"], l["carga"]) for l in dados["formadores"]],
            [(self.joao, [], [], 0), (self.marina, [self.ruah], [self.ana, self.bia], 2)],
        )
        self.assertEqual(dados["sem_responsavel"], [self.caio])
        self.assertEqual(dados["sem_frente"], [self.joao])
        self.assertEqual(
            dados["frentes"],
            [{"frente": self.servos, "formadores": []}, {"frente": self.ruah, "formadores": [self.marina]}],
        )
        self.assertEqual(
            [a.tipo for a in dados["avisos"]],
            ["perseverante_sem_responsavel", "formador_sem_frente", "frente_sem_formador"],
        )

    def test_formador_inativo_com_perseverantes_continua_na_lista(self):
        services.atribuir_perseverantes(self.joao.pk, [self.ana.pk], HOJE)
        self.joao.ativo = False
        self.joao.save()
        dados = services.responsabilidades_do_ciclo(self.turma.pk, HOJE)
        self.assertIn(self.joao, [l["formador"] for l in dados["formadores"]])
        self.assertIn("formador_inativo_com_perseverantes", [a.tipo for a in dados["avisos"]])
        self.assertNotIn(self.joao, dados["sem_frente"])

    def test_sem_ciclo_usa_a_turma_de_hoje(self):
        self.assertEqual(services.responsabilidades_do_ciclo(None, HOJE)["ciclo"], self.turma)
        self.assertIsNone(services.responsabilidades_do_ciclo(None, HOJE.replace(year=2030)))

    def test_turma_inexistente_e_erro(self):
        with self.assertRaises(ValidationError):
            services.responsabilidades_do_ciclo(999, HOJE)

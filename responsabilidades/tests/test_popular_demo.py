"""O popular_demo cria as frentes e distribui frentes e perseverantes entre os formadores."""
from io import StringIO

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from cadastros.models import Ciclo
from responsabilidades import services
from responsabilidades.models import Frente


@override_settings(DEBUG=True)
class PopularDemoResponsabilidadesTests(TestCase):
    def setUp(self):
        call_command("popular_demo", "--senha", "Demo-teste-2026", stdout=StringIO())
        self.turma = Ciclo.objects.get()
        self.dados = services.responsabilidades_do_ciclo(self.turma.pk, self.turma.inicio)

    def test_cria_as_cinco_frentes(self):
        self.assertEqual(Frente.objects.count(), 5)

    def test_frentes_entre_os_formadores(self):
        linhas = self.dados["formadores"]
        com_frente = [l for l in linhas if l["frentes"]]
        self.assertEqual(len(linhas) - len(com_frente), 1)  # um formador sem frente, de propósito
        self.assertTrue(all(1 <= len(l["frentes"]) <= 2 for l in com_frente))
        self.assertTrue(all(1 <= len(f["formadores"]) <= 2 for f in self.dados["frentes"]))

    def test_perseverantes_entre_os_formadores(self):
        self.assertEqual(len(self.dados["sem_responsavel"]), 2)
        self.assertEqual(sum(l["carga"] for l in self.dados["formadores"]), 9)
        self.assertTrue(any(len(services.historico_do_perseverante(p.pk)) == 2
                            for l in self.dados["formadores"] for p in l["perseverantes"]))

    def test_avisos_de_proposito(self):
        tipos = [a.tipo for a in self.dados["avisos"]]
        self.assertEqual(tipos.count("perseverante_sem_responsavel"), 2)
        self.assertEqual(tipos.count("formador_sem_frente"), 1)

    def test_continua_recusando_banco_com_dados(self):
        with self.assertRaisesMessage(CommandError, "só preenche um banco vazio"):
            call_command("popular_demo", "--senha", "Demo-teste-2026", stdout=StringIO())

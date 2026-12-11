"""O comando popular_demo: preenche só banco vazio e nunca produção sem pedir."""
from io import StringIO

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from acesso.models import Usuario
from cadastros.models import Ciclo, Formador, Indicado, Perseverante
from cronograma.models import Formacao
from presenca.models import Presenca


def rodar(*args):
    saida = StringIO()
    call_command("popular_demo", *args, stdout=saida)
    return saida.getvalue()


@override_settings(DEBUG=True)
class PopularDemoTests(TestCase):
    def test_preenche_turma_cronograma_presencas_e_nomes(self):
        saida = rodar("--senha", "Demo-teste-2026")
        self.assertIn("Dados de demonstração criados", saida)
        self.assertEqual(Ciclo.objects.count(), 1)
        self.assertEqual(Formador.objects.count(), 6)
        self.assertEqual(Perseverante.objects.filter(ativo=False).count(), 1)
        self.assertTrue(Formacao.objects.filter(situacao="realizada").exists())
        self.assertTrue(Formacao.objects.filter(situacao="prevista", formador__isnull=True).exists())
        self.assertTrue(Presenca.objects.exists())
        self.assertEqual(Indicado.objects.count(), 8)
        login = Usuario.objects.get(username="formador.demo")
        self.assertTrue(login.check_password("Demo-teste-2026"))
        self.assertEqual(Formador.objects.get(usuario=login).nome, "Marina Alves")

    def test_sem_senha_gera_uma_e_mostra_no_fim(self):
        self.assertIn("anote, não aparece de novo", rodar())

    def test_recusa_banco_que_ja_tem_dados(self):
        rodar("--senha", "Demo-teste-2026")
        with self.assertRaisesMessage(CommandError, "só preenche um banco vazio"):
            rodar("--senha", "Demo-teste-2026")


@override_settings(DEBUG=False)
class PopularDemoEmProducaoTests(TestCase):
    def test_recusa_sem_permissao_explicita(self):
        with self.assertRaisesMessage(CommandError, "--permitir-producao"):
            rodar()
        self.assertFalse(Ciclo.objects.exists())

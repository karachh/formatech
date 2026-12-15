"""A turma que as telas abrem sem escolha: a de hoje; se não houver, a próxima aberta."""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from acesso.models import Usuario
from cadastros import services
from cadastros.models import Ciclo

HOJE = timezone.localdate()


def turma(nome, comeca_em, dias=100, **extra):
    inicio = HOJE + timedelta(days=comeca_em)
    return Ciclo.objects.create(nome=nome, inicio=inicio, fim=inicio + timedelta(days=dias), **extra)


class CicloPadraoTests(TestCase):
    def test_turma_em_andamento_vem_primeiro(self):
        atual = turma("Atual", -10)
        turma("Futura", 200)
        self.assertEqual(services.buscar_ciclo_padrao(HOJE), atual)

    def test_sem_turma_hoje_vem_a_proxima_aberta_e_nao_a_passada(self):
        turma("Passada", -300)
        turma("Depois", 400)
        turma("Encerrada antes de começar", 150, dias=30, situacao=Ciclo.Situacao.ENCERRADO)
        proxima = turma("Próxima", 200)
        self.assertEqual(services.buscar_ciclo_padrao(HOJE), proxima)

    def test_sem_turma_nenhuma(self):
        turma("Passada", -300)
        self.assertIsNone(services.buscar_ciclo_padrao(HOJE))


class TelasAbremNaProximaTurmaTests(TestCase):
    """Sem turma em andamento, as telas com seletor de turma abrem na próxima."""

    def setUp(self):
        turma("Passada", -300)
        self.proxima = turma("Próxima", 30)
        self.coordenador = Usuario.objects.create_user("coord", password="x", perfil=Usuario.Perfil.COORDENADOR)
        self.client.force_login(self.coordenador)

    def turma_mostrada(self, url):
        resposta = self.client.get(url)
        self.assertEqual(resposta.status_code, 200)
        return resposta

    def test_responsabilidades(self):
        resposta = self.turma_mostrada(reverse("responsabilidades:responsabilidades"))
        self.assertEqual(resposta.context["dados"]["ciclo"], self.proxima)

    def test_perseverantes(self):
        self.assertEqual(self.turma_mostrada(reverse("cadastros:perseverantes")).context["ciclo"], self.proxima)

    def test_cronograma_e_carga(self):
        self.assertEqual(self.turma_mostrada(reverse("cronograma:cronograma")).context["ciclo"], self.proxima)
        self.assertEqual(self.turma_mostrada(reverse("cronograma:carga")).context["ciclo"], self.proxima)

    def test_frequencia(self):
        self.assertEqual(self.turma_mostrada(reverse("presenca:frequencia")).context["ciclo_id"], self.proxima.pk)

    def test_meu_cronograma_do_formador(self):
        formador = Usuario.objects.create_user("ana", password="x", perfil=Usuario.Perfil.FORMADOR)
        self.client.force_login(formador)
        self.assertEqual(self.turma_mostrada(reverse("cronograma:meu_cronograma")).context["ciclo"], self.proxima)

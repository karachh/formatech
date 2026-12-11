"""Calendário do mês e próximas formações da tela inicial."""
from datetime import date

from django.test import TestCase
from django.urls import reverse

from acesso.models import Usuario
from cadastros.models import Formador, Tema
from cronograma import services
from cronograma.models import Formacao

HOJE = date(2026, 12, 10)


class CalendarioTests(TestCase):
    def setUp(self):
        self.ana = Formador.objects.create(nome="Ana", inicio_servico=date(2020, 1, 1))
        self.tema = Tema.objects.create(nome="Kerigma", rotulo="1")
        self.dia_12 = Formacao.objects.create(data=date(2026, 12, 12), tema=self.tema, formador=self.ana)
        self.cancelada = Formacao.objects.create(data=date(2026, 12, 19), descricao="Louvor", situacao="cancelada")
        self.realizada = Formacao.objects.create(data=date(2026, 12, 5), tema=self.tema, situacao="realizada")

    def test_semanas_de_domingo_a_sabado_com_as_bordas(self):
        cal = services.calendario_do_mes("2026-12", HOJE)
        self.assertEqual(cal["titulo"], "dezembro de 2026")
        self.assertEqual(cal["semanas"][0][0]["data"], date(2026, 11, 29))  # domingo
        self.assertEqual(cal["semanas"][-1][-1]["data"], date(2027, 1, 2))  # sábado
        self.assertFalse(cal["semanas"][0][0]["do_mes"])

    def test_cada_dia_traz_as_formacoes_inclusive_canceladas(self):
        dias = {dia["data"]: dia for semana in services.calendario_do_mes("2026-12", HOJE)["semanas"] for dia in semana}
        self.assertEqual(dias[date(2026, 12, 12)]["formacoes"], [self.dia_12])
        self.assertEqual(dias[date(2026, 12, 19)]["formacoes"], [self.cancelada])
        self.assertTrue(dias[HOJE]["hoje"])

    def test_vizinhos_atravessam_o_ano(self):
        cal = services.calendario_do_mes("2026-12", HOJE)
        self.assertEqual(cal["proximo"]["valor"], "2027-01")
        self.assertEqual(services.calendario_do_mes("2027-01", HOJE)["anterior"]["valor"], "2026-12")

    def test_mes_vazio_ou_invalido_abre_o_mes_de_hoje(self):
        self.assertTrue(services.calendario_do_mes(None, HOJE)["do_mes_atual"])
        self.assertEqual(services.calendario_do_mes("2027-01", HOJE)["do_mes_atual"], False)

    def test_proximas_so_previstas_de_hoje_em_diante_com_dias_que_faltam(self):
        proximas = services.proximas_formacoes(HOJE)
        self.assertEqual(proximas, [(self.dia_12, 2)])


class TelaInicialComCalendarioTests(TestCase):
    def setUp(self):
        Formacao.objects.create(data=date(2027, 1, 9), descricao="Retiro de janeiro")

    def entrar(self, perfil):
        usuario = Usuario.objects.create_user(username=perfil, password="x", perfil=perfil)
        self.client.force_login(usuario)

    def test_coordenador_ve_o_mes_pedido_e_o_cartao_da_formacao(self):
        self.entrar(Usuario.Perfil.COORDENADOR)
        resposta = self.client.get(reverse("acesso:home"), {"mes": "2027-01"})
        self.assertContains(resposta, "Janeiro de 2027")
        self.assertContains(resposta, 'popovertarget="formacao-')
        self.assertContains(resposta, "Editar formação")

    def test_formador_ve_o_calendario_sem_atalhos_de_edicao(self):
        self.entrar(Usuario.Perfil.FORMADOR)
        resposta = self.client.get(reverse("acesso:home"), {"mes": "2027-01"})
        self.assertContains(resposta, "Retiro de janeiro")
        self.assertNotContains(resposta, "Editar formação")

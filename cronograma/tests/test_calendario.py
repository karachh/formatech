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
        self.assertEqual(cal["semanas"][-1][-1]["data"], date(2027, 1, 9))  # sábado da 6ª semana
        self.assertFalse(cal["semanas"][0][0]["do_mes"])

    def test_todo_mes_tem_seis_semanas_para_a_altura_nao_mudar(self):
        # fevereiro de 2026 cabe em 4 semanas; agosto de 2026 (31 dias, começa no sábado) precisa de 6.
        for valor in ("2026-02", "2026-08", "2026-12"):
            with self.subTest(valor):
                self.assertEqual(len(services.calendario_do_mes(valor, HOJE)["semanas"]), 6)

    def test_meses_para_ir_direto(self):
        cal = services.calendario_do_mes("2027-03", HOJE)
        self.assertEqual((cal["ano"], cal["mes"]), (2027, "03"))
        self.assertEqual(cal["meses"][0], ("01", "jan"))
        self.assertEqual(cal["meses"][-1], ("12", "dez"))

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

    def test_titulo_abre_o_seletor_de_mes(self):
        self.entrar(Usuario.Perfil.COORDENADOR)
        resposta = self.client.get(reverse("acesso:home"), {"mes": "2027-01"})
        self.assertContains(resposta, 'popovertarget="cal-meses"')
        self.assertContains(resposta, 'name="mes" value="2027-05"')
        self.assertContains(resposta, 'value="2027-01" data-mes="01" aria-current="date"')

    def test_formador_ve_o_calendario_sem_atalhos_de_edicao(self):
        self.entrar(Usuario.Perfil.FORMADOR)
        resposta = self.client.get(reverse("acesso:home"), {"mes": "2027-01"})
        self.assertContains(resposta, "Retiro de janeiro")
        self.assertNotContains(resposta, "Editar formação")
        self.assertNotContains(resposta, "/excluir/")

    def test_o_mesmo_calendario_do_cronograma_com_blocos_que_o_js_troca(self):
        self.entrar(Usuario.Perfil.COORDENADOR)
        resposta = self.client.get(reverse("acesso:home"), {"mes": "2027-01"})
        self.assertContains(resposta, 'id="calendario" data-calendario data-troca-mes', count=1)
        self.assertContains(resposta, 'id="cartoes-calendario" data-troca-mes', count=1)
        self.assertContains(resposta, 'core/calendario.js')
        # No início, o título do mês é h2; os links de mês ficam no endereço do início.
        self.assertContains(resposta, '<h2 id="cal-t">')
        self.assertContains(resposta, 'href="?mes=2027-02#calendario" data-mes-link="proximo"')

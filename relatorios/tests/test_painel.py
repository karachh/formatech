from datetime import date

from django.test import TestCase
from django.urls import reverse

from acesso.models import Usuario
from cadastros.models import Ciclo, Formador, Perseverante, Tema
from cronograma import services as cronograma
from cronograma.models import Formacao
from presenca.models import Presenca
from relatorios import services

HOJE = date(2027, 4, 15)


class PainelTests(TestCase):
    def setUp(self):
        self.ciclo = Ciclo.objects.create(nome="Perseverança 2027", inicio=date(2027, 2, 1), fim=date(2027, 11, 30))
        self.ana = Formador.objects.create(nome="Ana", inicio_servico=date(2020, 1, 1), capacitado=True)
        self.kerigma = Tema.objects.create(nome="Kerigma", rotulo="1")
        self.oracao = Tema.objects.create(nome="Oração", rotulo="2")
        self.igreja = Tema.objects.create(nome="Igreja", rotulo="3")
        self.perseverante = Perseverante.objects.create(nome="Bia", ciclo=self.ciclo)

        self.realizada = Formacao.objects.create(
            data=date(2027, 4, 10), tema=self.kerigma, formador=self.ana, situacao=Formacao.Situacao.REALIZADA
        )
        self.proxima = Formacao.objects.create(data=date(2027, 4, 17), tema=self.oracao, formador=self.ana)
        self.sem_formador = Formacao.objects.create(data=date(2027, 4, 24), tema=self.igreja)

    def test_proxima_e_a_primeira_prevista_a_partir_de_hoje(self):
        painel = services.painel_do_coordenador(HOJE)
        self.assertEqual(painel["proxima"], self.proxima)
        self.assertEqual(painel["dias_ate_proxima"], 2)

    def test_pendencias_listam_sem_formador_e_sem_presenca(self):
        painel = services.painel_do_coordenador(HOJE)
        self.assertEqual(painel["sem_formador"], [self.sem_formador])
        self.assertEqual(painel["sem_presenca"], [self.realizada])

    def test_presenca_lancada_tira_a_pendencia_e_entra_na_media(self):
        Presenca.objects.create(formacao=self.realizada, perseverante=self.perseverante, situacao="presente")
        painel = services.painel_do_coordenador(HOJE)
        self.assertEqual(painel["sem_presenca"], [])
        self.assertEqual(painel["presenca_media"], 100)

    def test_sem_presenca_lancada_a_media_fica_vazia(self):
        self.assertIsNone(services.painel_do_coordenador(HOJE)["presenca_media"])

    def test_trilha_da_apostila_segue_a_ordem_e_a_situacao(self):
        trilha = cronograma.trilha_da_apostila(self.ciclo)
        self.assertEqual(
            [(tema.nome, situacao) for tema, situacao in trilha],
            [("Kerigma", "realizados"), ("Oração", "agendados"), ("Igreja", "agendados")],
        )

    def test_aviso_aparece_quando_o_formador_ja_deu_o_tema(self):
        self.proxima.tema = self.kerigma
        self.proxima.save()
        painel = services.painel_do_coordenador(HOJE)
        self.assertEqual(len(painel["avisos_proxima"]), 1)

    def test_fora_de_ciclo_o_painel_vem_vazio(self):
        self.assertEqual(services.painel_do_coordenador(date(2030, 1, 1)), {"ciclo": None})

    def test_painel_do_formador_traz_a_proxima_data_dele(self):
        usuario = Usuario.objects.create_user(username="ana", password="x", perfil=Usuario.Perfil.FORMADOR)
        self.ana.usuario = usuario
        self.ana.save()
        painel = services.painel_do_formador(usuario.pk, HOJE)
        self.assertEqual(painel["minha_proxima"], self.proxima)
        self.assertEqual(painel["agenda"], [self.proxima, self.sem_formador])


class TelaInicialTests(TestCase):
    def test_coordenador_ve_o_painel_e_o_botao_de_tema(self):
        coordenador = Usuario.objects.create_user(username="coord", password="x", perfil=Usuario.Perfil.COORDENADOR)
        self.client.force_login(coordenador)
        resposta = self.client.get(reverse("acesso:home"))
        self.assertContains(resposta, "data-alternar-tema")
        self.assertContains(resposta, 'aria-current="page"')

    def test_menu_marca_a_tela_atual(self):
        coordenador = Usuario.objects.create_user(username="coord", password="x", perfil=Usuario.Perfil.COORDENADOR)
        self.client.force_login(coordenador)
        resposta = self.client.get(reverse("cadastros:ciclos"))
        self.assertContains(resposta, f'<a href="{reverse("cadastros:ciclos")}" aria-current="page">Ciclos</a>', html=True)

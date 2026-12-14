from datetime import date

from django.test import TestCase
from django.urls import reverse

from acesso.models import Usuario
from cadastros.models import Ciclo, Tema
from cronograma import services
from cronograma.models import Formacao

URL = reverse("cronograma:cobertura")
CRONOGRAMA = reverse("cronograma:cronograma")


class CoberturaServicoTests(TestCase):
    def setUp(self):
        self.ciclo = Ciclo.objects.create(nome="2027", inicio=date(2027, 2, 1), fim=date(2027, 12, 15))
        self.a = Tema.objects.create(nome="A", tipo="apostila", rotulo="1")
        self.b = Tema.objects.create(nome="B", tipo="apostila", rotulo="1")
        self.c = Tema.objects.create(nome="C", tipo="apostila", rotulo="2")
        self.opcional = Tema.objects.create(nome="Convidado", tipo="opcional")

    def formacao(self, tema, situacao, dia=10):
        return Formacao.objects.create(data=date(2027, 3, dia), tema=tema, situacao=situacao)

    def nomes(self, lista):
        return [t.nome for t in lista]

    def test_sem_formacoes_tudo_nao_alocado(self):
        c = services.classificar_cobertura(self.ciclo)
        self.assertEqual(self.nomes(c["nao_alocados"]), ["A", "B", "C"])
        self.assertEqual((c["agendados"], c["realizados"]), ([], []))

    def test_classifica_agendado_e_realizado(self):
        self.formacao(self.a, "prevista")
        self.formacao(self.b, "realizada", 11)
        c = services.classificar_cobertura(self.ciclo)
        self.assertEqual(self.nomes(c["agendados"]), ["A"])
        self.assertEqual(self.nomes(c["realizados"]), ["B"])
        self.assertEqual(self.nomes(c["nao_alocados"]), ["C"])

    def test_cancelada_volta_a_nao_alocado(self):
        self.formacao(self.a, "cancelada")
        c = services.classificar_cobertura(self.ciclo)
        self.assertIn("A", self.nomes(c["nao_alocados"]))

    def test_realizada_vence_prevista_no_mesmo_tema(self):
        self.formacao(self.a, "prevista")
        self.formacao(self.a, "realizada", 11)
        c = services.classificar_cobertura(self.ciclo)
        self.assertEqual(self.nomes(c["realizados"]), ["A"])
        self.assertEqual(c["agendados"], [])

    def test_opcionais_ficam_fora(self):
        self.formacao(self.opcional, "realizada")
        c = services.classificar_cobertura(self.ciclo)
        todos = c["nao_alocados"] + c["agendados"] + c["realizados"]
        self.assertNotIn("Convidado", self.nomes(todos))

    def test_formacao_de_outro_ciclo_nao_conta(self):
        Formacao.objects.create(data=date(2030, 3, 10), tema=self.a, situacao="realizada")
        c = services.classificar_cobertura(self.ciclo)
        self.assertIn("A", self.nomes(c["nao_alocados"]))

    # A soma das três listas é o total de temas da apostila

    def test_soma_das_listas_e_o_total_de_temas(self):
        self.formacao(self.a, "prevista")
        self.formacao(self.b, "realizada", 11)
        c = services.classificar_cobertura(self.ciclo)
        total = len(c["nao_alocados"]) + len(c["agendados"]) + len(c["realizados"])
        self.assertEqual(total, Tema.objects.filter(tipo="apostila").count())


class CoberturaTelaTests(TestCase):
    """A cobertura é a visão ?visao=cobertura do cronograma do coordenador."""

    def setUp(self):
        self.ciclo = Ciclo.objects.create(nome="2027", inicio=date(2027, 2, 1), fim=date(2027, 12, 15))
        self.kerigma = Tema.objects.create(nome="Kerigma", tipo="apostila", rotulo="1")
        self.entrar(Usuario.Perfil.COORDENADOR)

    def entrar(self, perfil):
        self.client.force_login(Usuario.objects.create_user(username=perfil, password="x", perfil=perfil))

    def abrir(self, **extra):
        return self.client.get(CRONOGRAMA, {"ciclo": self.ciclo.pk, "visao": "cobertura", **extra})

    def test_mostra_os_tres_blocos(self):
        oracao = Tema.objects.create(nome="Oração", tipo="apostila", rotulo="2")
        missao = Tema.objects.create(nome="Missão", tipo="apostila", rotulo="3")
        Formacao.objects.create(data=date(2027, 3, 6), tema=oracao)
        Formacao.objects.create(data=date(2027, 3, 13), tema=missao, situacao="realizada")
        resposta = self.abrir()
        self.assertEqual(resposta.context["visao"], "cobertura")
        self.assertContains(resposta, "Não alocados (1)")
        self.assertContains(resposta, "Agendados (1)")
        self.assertContains(resposta, "Realizados (1)")
        self.assertTemplateUsed(resposta, "cronograma/_cobertura.html")
        self.assertNotContains(resposta, "data-lote")  # a tabela da lista não aparece

    def test_blocos_vazios_avisam(self):
        resposta = self.abrir()
        self.assertContains(resposta, "Nenhum tema agendado.")
        self.assertContains(resposta, "Nenhum tema realizado.")

    def test_sem_tema_da_apostila_mostra_a_tela_vazia(self):
        self.kerigma.delete()
        self.assertContains(self.abrir(), "Nenhum tema da apostila cadastrado")

    def test_sem_turma_pede_para_escolher(self):
        Ciclo.objects.all().delete()
        Ciclo.objects.create(nome="Antiga", inicio=date(2001, 1, 1), fim=date(2001, 12, 31))
        resposta = self.client.get(CRONOGRAMA, {"visao": "cobertura"})
        self.assertContains(resposta, "Escolha uma turma")
        self.assertNotContains(resposta, "Não alocados")
        self.assertTemplateNotUsed(resposta, "cronograma/_cobertura.html")

    def test_cobertura_e_uma_das_visoes(self):
        resposta = self.client.get(CRONOGRAMA, {"ciclo": self.ciclo.pk})
        cobertura = next(v for v in resposta.context["visoes"] if v["chave"] == "cobertura")
        self.assertIn("visao=cobertura", cobertura["url"])
        self.assertIn(f"ciclo={self.ciclo.pk}", cobertura["url"])
        self.assertNotContains(resposta, "Não alocados")

    def test_lista_longa_mostra_todos_e_rola_por_dentro(self):
        for n in range(2, 11):
            Tema.objects.create(nome=f"Tema {n:02d}", tipo="apostila", rotulo="1")
        resposta = self.abrir()
        self.assertContains(resposta, "Não alocados (10)")
        self.assertContains(resposta, "Tema 10")
        self.assertContains(resposta, "rola-dentro", count=1)
        self.assertNotContains(resposta, "mais-temas")

    def test_lista_curta_nao_rola(self):
        self.assertNotContains(self.abrir(), "rola-dentro")


class EnderecoAntigoDaCoberturaTests(TestCase):
    """/cobertura/ continua existindo, mas leva à visão do cronograma."""

    def setUp(self):
        self.ciclo = Ciclo.objects.create(nome="2027", inicio=date(2027, 2, 1), fim=date(2027, 12, 15))

    def entrar(self, perfil):
        self.client.force_login(Usuario.objects.create_user(username=perfil, password="x", perfil=perfil))

    def test_redireciona_preservando_a_turma(self):
        self.entrar(Usuario.Perfil.COORDENADOR)
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk})
        self.assertRedirects(resposta, f"{CRONOGRAMA}?visao=cobertura&ciclo={self.ciclo.pk}", fetch_redirect_response=False)

    def test_sem_turma_redireciona_so_com_a_visao(self):
        self.entrar(Usuario.Perfil.COORDENADOR)
        self.assertRedirects(self.client.get(URL), f"{CRONOGRAMA}?visao=cobertura", fetch_redirect_response=False)

    def test_turma_invalida_cai_na_turma_de_hoje_sem_erro(self):
        # Antes dava 404; agora o filtro do cronograma ignora o id ruim.
        self.entrar(Usuario.Perfil.COORDENADOR)
        for ciclo in ("abc", "999999"):
            with self.subTest(ciclo=ciclo):
                resposta = self.client.get(URL, {"ciclo": ciclo}, follow=True)
                self.assertEqual(resposta.status_code, 200)
                self.assertEqual(resposta.context["visao"], "cobertura")

    def test_formador_cai_no_bloqueio_do_cronograma(self):
        self.entrar(Usuario.Perfil.FORMADOR)
        self.assertEqual(self.client.get(URL, {"ciclo": self.ciclo.pk}, follow=True).status_code, 403)

    def test_anonimo_vai_para_o_login(self):
        resposta = self.client.get(URL, follow=True)
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("login", resposta.redirect_chain[-1][0])

from django.contrib.staticfiles import finders
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from acesso.models import Usuario

SENHA = "senha-teste-123"


class AutenticacaoTests(TestCase):
    def setUp(self):
        self.coordenador = Usuario.objects.create_user(
            username="coord", password=SENHA, perfil=Usuario.Perfil.COORDENADOR
        )
        self.formador = Usuario.objects.create_user(
            username="form", password=SENHA, perfil=Usuario.Perfil.FORMADOR
        )

    def test_anonimo_na_home_vai_para_o_login(self):
        home = reverse("acesso:home")
        resposta = self.client.get(home)
        self.assertRedirects(resposta, f"{reverse('acesso:login')}?next={home}")

    def test_anonimo_em_ciclos_vai_para_o_login(self):
        ciclos = reverse("cadastros:ciclos")
        resposta = self.client.get(ciclos)
        self.assertRedirects(resposta, f"{reverse('acesso:login')}?next={ciclos}")

    def test_raiz_leva_para_a_home(self):
        self.client.force_login(self.coordenador)
        self.assertRedirects(self.client.get("/"), reverse("acesso:home"))

    def test_createsuperuser_grava_o_perfil_informado(self):
        call_command(
            "createsuperuser", interactive=False, username="admin", email="", perfil="coordenador", verbosity=0
        )
        self.assertEqual(Usuario.objects.get(username="admin").perfil, Usuario.Perfil.COORDENADOR)

    def test_tela_de_login_abre_sem_estar_logado(self):
        self.assertEqual(self.client.get(reverse("acesso:login")).status_code, 200)

    def test_login_traz_a_chama_da_vela(self):
        resposta = self.client.get(reverse("acesso:login"))
        self.assertContains(resposta, 'class="vela"')
        self.assertContains(resposta, "core/santos/login-madalena.jpg")
        self.assertContains(resposta, "core/vela.js")
        # Em produção o manifesto do whitenoise dá erro 500 se o arquivo faltar.
        self.assertIsNotNone(finders.find("core/vela.js"))
        self.assertIsNotNone(finders.find("core/santos/login-madalena.jpg"))

    def test_login_valido_vai_para_a_home(self):
        resposta = self.client.post(
            reverse("acesso:login"), {"username": "coord", "senha": SENHA}
        )
        self.assertRedirects(resposta, reverse("acesso:home"))

    def test_login_com_senha_errada_mostra_erro(self):
        resposta = self.client.post(
            reverse("acesso:login"), {"username": "coord", "senha": "errada"}
        )
        self.assertContains(resposta, "Usuário ou senha inválidos.")

    def test_logout_encerra_a_sessao(self):
        self.client.force_login(self.coordenador)
        self.client.post(reverse("acesso:logout"))
        resposta = self.client.get(reverse("acesso:home"))
        self.assertEqual(resposta.status_code, 302)

    def test_menu_completo_para_coordenador(self):
        self.client.force_login(self.coordenador)
        resposta = self.client.get(reverse("acesso:home"))
        for item in ("Cronograma", "Turmas", "Perseverantes", "Formadores", "Responsabilidades"):
            self.assertContains(resposta, item)

    def test_menu_reduzido_para_formador(self):
        self.client.force_login(self.formador)
        resposta = self.client.get(reverse("acesso:home"))
        itens = [i["rotulo"] for g in resposta.context["menu"] for i in g["itens"]]
        self.assertEqual(itens, ["Início", "Cronograma", "Perseverantes", "Nomes para GP"])

    def test_formador_consulta_turmas_mas_nao_abre_nem_encerra(self):
        self.client.force_login(self.formador)
        resposta = self.client.get(reverse("cadastros:ciclos"))
        self.assertEqual(resposta.status_code, 200)
        self.assertNotContains(resposta, "Abrir uma turma")
        self.assertNotContains(resposta, "Encerrar")
        resposta = self.client.post(reverse("cadastros:ciclos"), {"nome": "X", "inicio": "2030-01-01", "fim": "2030-12-01"})
        self.assertEqual(resposta.status_code, 403)

    def test_coordenador_abre_ciclos(self):
        self.client.force_login(self.coordenador)
        resposta = self.client.get(reverse("cadastros:ciclos"))
        self.assertEqual(resposta.status_code, 200)

    def test_senha_e_gravada_com_hash(self):
        self.assertNotEqual(self.coordenador.password, SENHA)
        self.assertTrue(self.coordenador.password.startswith("pbkdf2_"))
        self.assertTrue(self.coordenador.check_password(SENHA))

"""Limite de tentativas de login e validadores de senha."""
from django.core.exceptions import ValidationError
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from acesso import services
from acesso.backends import ip_do_cliente
from acesso.models import TentativaLogin, Usuario

LOGIN = reverse("acesso:login")
SENHA = "senha-teste-123"


class LimiteDeLoginTests(TestCase):
    def setUp(self):
        Usuario.objects.create_user(username="coord", password=SENHA, perfil=Usuario.Perfil.COORDENADOR, is_staff=True)

    def errar(self, vezes, username="coord", ip="10.0.0.1"):
        for _ in range(vezes):
            self.client.post(LOGIN, {"username": username, "senha": "errada"}, REMOTE_ADDR=ip)

    def entrar(self, ip):
        return self.client.post(LOGIN, {"username": "coord", "senha": SENHA}, REMOTE_ADDR=ip)

    def test_cinco_erros_bloqueiam_aquele_ip_ate_com_a_senha_certa(self):
        self.errar(services.FALHAS_POR_LOGIN)
        self.assertContains(self.entrar("10.0.0.1"), services.MENSAGEM_BLOQUEIO)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_erros_de_um_ip_nao_travam_o_dono_da_conta_em_outro(self):
        self.errar(services.FALHAS_POR_LOGIN * 3)
        self.assertRedirects(self.entrar("10.0.0.9"), reverse("acesso:home"))

    def test_erros_espalhados_por_muitos_ips_bloqueiam_o_login(self):
        for i in range(services.FALHAS_POR_LOGIN_DE_TODOS_OS_IPS):
            self.errar(1, ip=f"10.0.1.{i}")
        self.assertContains(self.entrar("10.0.0.9"), services.MENSAGEM_BLOQUEIO)

    def test_sem_ip_vale_o_limite_por_login(self):
        self.errar(services.FALHAS_POR_LOGIN)
        self.assertTrue(services.login_bloqueado("coord", None))

    def test_acertar_zera_as_falhas_do_login(self):
        self.errar(services.FALHAS_POR_LOGIN - 1)
        self.client.post(LOGIN, {"username": "coord", "senha": SENHA})
        self.assertFalse(TentativaLogin.objects.filter(username="coord").exists())

    def test_muitos_erros_do_mesmo_ip_em_logins_diferentes_bloqueiam_o_ip(self):
        for i in range(services.FALHAS_POR_IP):
            self.errar(1, username=f"chute{i}")
        resposta = self.client.post(LOGIN, {"username": "coord", "senha": SENHA}, REMOTE_ADDR="10.0.0.1")
        self.assertContains(resposta, services.MENSAGEM_BLOQUEIO)
        # De outro IP, o coordenador entra.
        resposta = self.client.post(LOGIN, {"username": "coord", "senha": SENHA}, REMOTE_ADDR="10.0.0.2")
        self.assertRedirects(resposta, reverse("acesso:home"))

    def test_bloqueio_vale_tambem_no_admin(self):
        self.errar(services.FALHAS_POR_LOGIN)
        self.client.post(reverse("admin:login"), {"username": "coord", "password": SENHA}, REMOTE_ADDR="10.0.0.1")
        self.assertNotIn("_auth_user_id", self.client.session)


class IpDoClienteTests(SimpleTestCase):
    def setUp(self):
        self.fabrica = RequestFactory()

    def test_fora_da_vercel_ignora_o_cabecalho_encaminhado(self):
        requisicao = self.fabrica.get("/", REMOTE_ADDR="10.0.0.1", HTTP_X_FORWARDED_FOR="1.2.3.4")
        self.assertEqual(ip_do_cliente(requisicao), "10.0.0.1")

    @override_settings(NA_VERCEL=True)
    def test_na_vercel_usa_o_primeiro_ip_encaminhado(self):
        requisicao = self.fabrica.get("/", REMOTE_ADDR="10.0.0.1", HTTP_X_FORWARDED_FOR="1.2.3.4, 10.0.0.1")
        self.assertEqual(ip_do_cliente(requisicao), "1.2.3.4")

    @override_settings(NA_VERCEL=True)
    def test_ip_invalido_vira_none(self):
        requisicao = self.fabrica.get("/", REMOTE_ADDR="", HTTP_X_FORWARDED_FOR="unknown")
        self.assertIsNone(ip_do_cliente(requisicao))


class ValidadoresDeSenhaTests(TestCase):
    def test_senha_curta_ou_comum_e_recusada(self):
        for senha in ["123", "12345678", "senha123"]:
            with self.subTest(senha=senha), self.assertRaises(ValidationError):
                services.criar_usuario("bia", Usuario.Perfil.FORMADOR, senha, senha)
        self.assertFalse(Usuario.objects.filter(username="bia").exists())

    def test_senha_forte_e_aceita(self):
        services.criar_usuario("bia", Usuario.Perfil.FORMADOR, "Retiro-de-Carnaval-2027", "Retiro-de-Carnaval-2027")
        self.assertTrue(Usuario.objects.filter(username="bia").exists())

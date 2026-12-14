"""O "desfazer" depois de uma ação: registro na sessão, uso único, validade e o botão na mensagem."""
from importlib import import_module
from unittest import mock

from django.conf import settings
from django.contrib.messages import get_messages
from django.contrib.messages.storage.base import Message
from django.contrib.messages.storage.fallback import FallbackStorage
from django.template.loader import render_to_string
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from acesso.models import Usuario
from core import desfazer

SENHA = "senha-teste-123"


def _request():
    """Requisição com sessão e mensagens em memória (sessão sem chave não toca no banco)."""
    request = RequestFactory().post("/")
    request.session = import_module(settings.SESSION_ENGINE).SessionStore()
    request._messages = FallbackStorage(request)
    return request


class OferecerConsumirTests(SimpleTestCase):
    def test_consumir_devolve_os_dados_oferecidos(self):
        request = _request()
        token = desfazer.oferecer(request, "Feito.", "/desfazer/", {"anteriores": {"12": 4, "15": None}})
        self.assertEqual(desfazer.consumir(request, token), {"anteriores": {"12": 4, "15": None}})

    def test_uso_unico(self):
        request = _request()
        token = desfazer.oferecer(request, "Feito.", "/desfazer/", [1, 2])
        self.assertEqual(desfazer.consumir(request, token), [1, 2])
        self.assertIsNone(desfazer.consumir(request, token))

    def test_token_invalido_ou_vazio(self):
        request = _request()
        desfazer.oferecer(request, "Feito.", "/desfazer/", 1)
        for token in ("nao-existe", "", None):
            self.assertIsNone(desfazer.consumir(request, token))
        self.assertEqual(len(request.session[desfazer.CHAVE]), 1)  # o registro válido continua lá

    def test_expira_em_10_minutos(self):
        request = _request()
        with mock.patch("core.desfazer._agora", return_value=1000.0):
            token = desfazer.oferecer(request, "Feito.", "/desfazer/", 1)
        with mock.patch("core.desfazer._agora", return_value=1000.0 + desfazer.VALIDADE - 1):
            self.assertEqual(desfazer.consumir(request, token), 1)

        with mock.patch("core.desfazer._agora", return_value=1000.0):
            token = desfazer.oferecer(request, "Feito.", "/desfazer/", 1)
        with mock.patch("core.desfazer._agora", return_value=1000.0 + desfazer.VALIDADE):
            self.assertIsNone(desfazer.consumir(request, token))
        self.assertNotIn(desfazer.CHAVE, request.session)  # o expirado sai da sessão

    def test_cada_oferta_tem_token_proprio(self):
        request = _request()
        a = desfazer.oferecer(request, "A.", "/a/", "a")
        b = desfazer.oferecer(request, "B.", "/b/", "b")
        self.assertNotEqual(a, b)
        self.assertEqual(desfazer.consumir(request, b), "b")
        self.assertEqual(desfazer.consumir(request, a), "a")

    def test_guarda_no_maximo_o_limite(self):
        request = _request()
        tokens = [desfazer.oferecer(request, "Feito.", "/d/", i) for i in range(desfazer.LIMITE + 3)]
        self.assertEqual(len(request.session[desfazer.CHAVE]), desfazer.LIMITE)
        self.assertIsNone(desfazer.consumir(request, tokens[0]))  # o mais antigo saiu
        self.assertEqual(desfazer.consumir(request, tokens[-1]), desfazer.LIMITE + 2)

    def test_dados_que_nao_sao_json_falham_ao_oferecer(self):
        request = _request()
        with self.assertRaises(TypeError):
            desfazer.oferecer(request, "Feito.", "/d/", {"quando": object()})
        self.assertNotIn(desfazer.CHAVE, request.session)

    def test_registra_a_mensagem_com_o_token(self):
        request = _request()
        token = desfazer.oferecer(request, "3 perseverantes agora com Marina.", "/d/", 1)
        mensagens = list(get_messages(request))
        self.assertEqual(len(mensagens), 1)
        self.assertEqual(str(mensagens[0]), "3 perseverantes agora com Marina.")
        self.assertEqual(mensagens[0].level_tag, "success")
        self.assertEqual(mensagens[0].extra_tags, f"desfazer {token}")


class IncludeDesfazerTests(SimpleTestCase):
    def _render(self, request, mensagem):
        return render_to_string("core/desfazer.html", {"mensagem": mensagem}, request=request)

    def test_mostra_o_form_para_a_url_guardada(self):
        request = _request()
        token = desfazer.oferecer(request, "Feito.", "/responsabilidades/desfazer/", 1)
        mensagem = list(get_messages(request))[0]
        html = self._render(request, mensagem)
        self.assertIn('<form method="post" action="/responsabilidades/desfazer/"', html)
        self.assertIn(f'name="token" value="{token}"', html)
        self.assertIn('name="csrfmiddlewaretoken"', html)
        self.assertIn("#i-desfazer", html)
        self.assertIn("Desfazer", html)

    def test_mensagem_comum_nao_tem_botao(self):
        request = _request()
        desfazer.oferecer(request, "Feito.", "/d/", 1)
        self.assertNotIn("<form", self._render(request, Message(25, "Salvo.")))

    def test_registro_ja_usado_nao_tem_botao(self):
        request = _request()
        token = desfazer.oferecer(request, "Feito.", "/d/", 1)
        mensagem = list(get_messages(request))[0]
        desfazer.consumir(request, token)
        self.assertNotIn("<form", self._render(request, mensagem))

    def test_registro_expirado_nao_tem_botao(self):
        request = _request()
        with mock.patch("core.desfazer._agora", return_value=1000.0):
            desfazer.oferecer(request, "Feito.", "/d/", 1)
        mensagem = list(get_messages(request))[0]
        with mock.patch("core.desfazer._agora", return_value=1000.0 + desfazer.VALIDADE):
            self.assertNotIn("<form", self._render(request, mensagem))


@override_settings(ROOT_URLCONF="core.tests.urls_desfazer")
class BaseComDesfazerTests(TestCase):
    """O caminho inteiro: ação, redirect, mensagem com o botão no base.html e o POST do botão."""

    def setUp(self):
        usuario = Usuario.objects.create_user(username="coord", password=SENHA, perfil=Usuario.Perfil.COORDENADOR)
        self.client.force_login(usuario)

    def test_mensagem_aparece_com_o_botao_e_o_token_vale_uma_vez(self):
        resposta = self.client.get(reverse("teste_oferecer"), follow=True)
        html = resposta.content.decode()
        self.assertIn("Ação feita.", html)
        self.assertIn(f'action="{reverse("teste_desfazer")}"', html)
        self.assertIn('class="recado"', html)  # continua sendo recado de sucesso, mesmo com extra_tags

        token = self.client.session[desfazer.CHAVE][0]["token"]
        self.assertIn(f'value="{token}"', html)
        primeira = self.client.post(reverse("teste_desfazer"), {"token": token}).json()
        segunda = self.client.post(reverse("teste_desfazer"), {"token": token}).json()
        self.assertEqual(primeira, {"dados": {"id": 7}})
        self.assertEqual(segunda, {"dados": None})

    def test_base_inclui_o_arrastar(self):
        html = self.client.get(reverse("cadastros:formadores")).content.decode()
        self.assertIn("core/arrastar.js", html)
        self.assertIn('id="i-arrastar"', html)
        self.assertIn('id="i-equipe"', html)
        self.assertIn('id="i-desfazer"', html)

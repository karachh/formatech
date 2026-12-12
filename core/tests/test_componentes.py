"""Peças compartilhadas pelas telas: atalhos, confirmação, tela vazia e banco de teste."""
import importlib
import os
from types import SimpleNamespace
from unittest import mock

from django.template.loader import render_to_string
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import reverse

from acesso.models import Usuario
from core import menu as menu_mod

SENHA = "senha-teste-123"


class BancoDeTesteTests(SimpleTestCase):
    """DB_TEST_NAME separa o banco de teste de cada worktree que roda testes ao mesmo tempo."""

    def _settings_com(self, **ambiente):
        import config.settings as modulo

        # Vazio conta como "não definido", e o .env não sobrescreve o que já está no ambiente.
        base = {"DATABASE_URL": "postgres://u:p@localhost:5432/formatech", "DB_TEST_NAME": ""}
        with mock.patch.dict(os.environ, {**base, **ambiente}):
            recarregado = importlib.reload(modulo)
            bancos = recarregado.DATABASES
        importlib.reload(modulo)  # devolve o módulo ao ambiente real
        return bancos

    def test_nome_do_banco_de_teste_vem_da_variavel(self):
        bancos = self._settings_com(DB_TEST_NAME="test_formatech_a")
        self.assertEqual(bancos["default"]["TEST"]["NAME"], "test_formatech_a")

    def test_sem_a_variavel_fica_o_padrao_do_django(self):
        bancos = self._settings_com()
        self.assertNotIn("TEST", bancos["default"])


class TelaVaziaTests(SimpleTestCase):
    def test_primeiro_uso_com_botao_que_abre_o_dialogo(self):
        html = render_to_string("core/vazio.html", {
            "titulo": "Nenhum formador cadastrado",
            "texto": "Cadastre quem dá as formações.",
            "acao_rotulo": "Cadastrar formador",
            "acao_dialogo": "dlg-cad",
        })
        self.assertIn("Nenhum formador cadastrado", html)
        self.assertIn("Cadastre quem dá as formações.", html)
        self.assertIn('commandfor="dlg-cad"', html)
        self.assertIn("#i-clareira", html)
        self.assertNotIn("vazio-tela filtro", html)

    def test_filtro_sem_resultado_com_link_para_limpar(self):
        html = render_to_string("core/vazio.html", {
            "tipo": "filtro",
            "titulo": "Nada encontrado com este filtro",
            "acao_rotulo": "Limpar filtro",
            "acao_url": "/perseverantes/",
        })
        self.assertIn("vazio-tela filtro", html)
        self.assertIn('href="/perseverantes/"', html)
        self.assertIn("#i-filtro", html)

    def test_sem_acao_nao_mostra_botao(self):
        html = render_to_string("core/vazio.html", {"titulo": "Ninguém nesta lista"})
        self.assertNotIn("<button", html)
        self.assertNotIn("<a ", html)


class AtalhosDoMenuTests(SimpleTestCase):
    def _menu(self, perfil, rota=None):
        usuario = SimpleNamespace(is_authenticated=True, perfil=perfil, Perfil=Usuario.Perfil)
        request = RequestFactory().get("/")
        request.user = usuario
        request.resolver_match = SimpleNamespace(view_name=rota) if rota else None
        return menu_mod.menu(request)

    def test_coordenador_tem_os_atalhos_das_telas_principais(self):
        teclas = dict(self._menu(Usuario.Perfil.COORDENADOR)["atalhos_ir"])
        self.assertEqual(teclas, {"i": "Início", "c": "Cronograma", "p": "Perseverantes", "d": "Distribuição"})

    def test_formador_vai_para_o_proprio_cronograma(self):
        contexto = self._menu(Usuario.Perfil.FORMADOR)
        itens = {item["atalho"]: item["url"] for grupo in contexto["menu"] for item in grupo["itens"] if item["atalho"]}
        self.assertEqual(itens["c"], reverse("cronograma:meu_cronograma"))
        self.assertEqual(set(itens), {"i", "c", "p"})

    def test_telas_que_viraram_aba_acendem_o_item_certo(self):
        casos = [
            (Usuario.Perfil.COORDENADOR, "cronograma:exportar", "Cronograma"),
            (Usuario.Perfil.COORDENADOR, "relatorios:fechamento", "Turmas"),
            (Usuario.Perfil.COORDENADOR, "presenca:frequencia", "Perseverantes"),
            (Usuario.Perfil.FORMADOR, "presenca:frequencia", "Perseverantes"),
        ]
        for perfil, rota, item in casos:
            with self.subTest(rota=rota, perfil=perfil):
                contexto = self._menu(perfil, rota)
                ativos = [i["rotulo"] for g in contexto["menu"] for i in g["itens"] if i["ativo"]]
                self.assertEqual(ativos, [item])

    def test_menu_do_coordenador_tem_nove_telas(self):
        rotulos = [i["rotulo"] for g in self._menu(Usuario.Perfil.COORDENADOR)["menu"] for i in g["itens"]]
        self.assertEqual(rotulos, [
            "Início", "Cronograma", "Turmas", "Perseverantes", "Formadores",
            "Distribuição", "Temas", "Nomes para GP", "Usuários",
        ])

    def test_menu_do_formador_tem_tres_telas(self):
        rotulos = [i["rotulo"] for g in self._menu(Usuario.Perfil.FORMADOR)["menu"] for i in g["itens"]]
        self.assertEqual(rotulos, ["Início", "Cronograma", "Perseverantes"])


class BaseComAtalhosTests(TestCase):
    def test_pagina_logada_tem_ajuda_de_atalhos_e_confirmacao(self):
        usuario = Usuario.objects.create_user(username="coord", password=SENHA, perfil=Usuario.Perfil.COORDENADOR)
        self.client.force_login(usuario)
        html = self.client.get(reverse("cadastros:formadores")).content.decode()
        self.assertIn('id="dlg-atalhos"', html)
        self.assertIn('id="dlg-confirmar"', html)
        self.assertIn('data-atalho-ir="c"', html)
        for script in ("atalhos.js", "lote.js", "linha.js"):
            self.assertIn(script, html)

    def test_login_nao_tem_ajuda_de_atalhos(self):
        html = self.client.get(reverse("acesso:login")).content.decode()
        self.assertNotIn('id="dlg-atalhos"', html)

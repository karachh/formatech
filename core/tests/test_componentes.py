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
        self.assertEqual(teclas, {"i": "Início", "c": "Cronograma", "p": "Perseverantes", "r": "Responsabilidades"})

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
            "Responsabilidades", "Temas", "Nomes para GP", "Usuários",
        ])

    def test_menu_do_formador_tem_quatro_telas(self):
        rotulos = [i["rotulo"] for g in self._menu(Usuario.Perfil.FORMADOR)["menu"] for i in g["itens"]]
        self.assertEqual(rotulos, ["Início", "Cronograma", "Perseverantes", "Nomes para GP"])


class ComentariosDeTemplateTests(SimpleTestCase):
    def test_comentario_de_uma_linha_nao_quebra_linha(self):
        # O {# #} do Django só vale numa linha: quebrado, ele aparece como texto na tela.
        import re
        from pathlib import Path

        from django.conf import settings

        quebrados = []
        for pasta in Path(settings.BASE_DIR).glob("*/templates"):
            for arquivo in pasta.rglob("*.html"):
                for trecho in re.findall(r"\{#.*?#\}", arquivo.read_text(encoding="utf-8"), re.S):
                    if "\n" in trecho:
                        quebrados.append(str(arquivo.relative_to(settings.BASE_DIR)))
        self.assertEqual(quebrados, [])


class PinturaDeFundoTests(SimpleTestCase):
    """Cada área do menu tem a sua pintura ao fundo; a subtela usa a da área acesa."""

    _menu = AtalhosDoMenuTests._menu

    def test_cada_area_tem_a_sua_pintura(self):
        casos = [
            (Usuario.Perfil.COORDENADOR, "acesso:home", "getsemani"),
            (Usuario.Perfil.COORDENADOR, "cronograma:cronograma", "aquino"),
            (Usuario.Perfil.FORMADOR, "cronograma:meu_cronograma", "aquino"),
            (Usuario.Perfil.COORDENADOR, "cadastros:ciclos", "maria"),
            (Usuario.Perfil.COORDENADOR, "cadastros:perseverantes", "miguel"),
            (Usuario.Perfil.COORDENADOR, "cadastros:formadores", "jose"),
            (Usuario.Perfil.COORDENADOR, "responsabilidades:responsabilidades", "mateus"),
            (Usuario.Perfil.COORDENADOR, "cadastros:temas", "sermao"),
            (Usuario.Perfil.COORDENADOR, "cadastros:indicados", "emaus"),
            (Usuario.Perfil.COORDENADOR, "acesso:usuarios", "prodigo"),
        ]
        for perfil, rota, nome in casos:
            with self.subTest(rota=rota):
                santo = self._menu(perfil, rota)["santo"]
                self.assertEqual(santo["imagem"], f"core/santos/fundo-{nome}.jpg")
                self.assertTrue(santo["credito"])

    def test_subtela_usa_a_pintura_da_area(self):
        for perfil in (Usuario.Perfil.COORDENADOR, Usuario.Perfil.FORMADOR):
            with self.subTest(perfil=perfil):
                santo = self._menu(perfil, "presenca:frequencia")["santo"]
                self.assertEqual(santo["imagem"], "core/santos/fundo-miguel.jpg")

    def test_areas_nao_repetem_pintura(self):
        # O cronograma do coordenador e o do formador são a mesma área.
        imagens = [imagem for rota, (imagem, _) in menu_mod.SANTOS.items() if rota != "cronograma:meu_cronograma"]
        self.assertEqual(len(imagens), len(set(imagens)))

    def test_tela_fora_das_areas_fica_sem_pintura(self):
        self.assertIsNone(self._menu(Usuario.Perfil.COORDENADOR, None)["santo"])

    def test_visitante_sem_login_nao_recebe_pintura(self):
        request = RequestFactory().get("/")
        request.user = SimpleNamespace(is_authenticated=False)
        self.assertNotIn("santo", menu_mod.menu(request))


class BaseComAtalhosTests(TestCase):
    def test_topo_fixo_e_pintura_da_area_ao_fundo(self):
        usuario = Usuario.objects.create_user(username="coord", password=SENHA, perfil=Usuario.Perfil.COORDENADOR)
        self.client.force_login(usuario)
        html = self.client.get(reverse("cadastros:formadores")).content.decode()
        self.assertIn("--fundo-santo: url('/static/core/santos/fundo-jose.jpg')", html)
        self.assertIn("Ao fundo: São José com o Menino (ilustração)", html)
        self.assertIn('class="santo-credito">Caravaggio, São Jerônimo escrevendo (1606)<', html)

    def test_tela_fora_das_areas_sem_pintura_de_fundo(self):
        from django.contrib.auth.models import AnonymousUser

        request = RequestFactory().get("/")
        request.user = AnonymousUser()
        html = render_to_string("core/base.html", {"santo": None}, request=request)
        self.assertNotIn("--fundo-santo", html)
        self.assertNotIn("Ao fundo:", html)

    def test_login_nao_tem_pintura_do_menu(self):
        html = self.client.get(reverse("acesso:login")).content.decode()
        self.assertNotIn("--fundo-santo", html)
        self.assertNotIn("Caravaggio, São Jerônimo", html)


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

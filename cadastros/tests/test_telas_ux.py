"""Telas de cadastros: ações em lote, edição na própria linha e telas vazias."""
from datetime import date

from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from acesso.models import Usuario
from cadastros.models import Ciclo, Formador, Indicado, Perseverante, Tema
from cadastros.tests.test_tela_ciclos import ComoCoordenador

FORMADORES = reverse("cadastros:formadores")
PERSEVERANTES = reverse("cadastros:perseverantes")
INDICADOS = reverse("cadastros:indicados")
TEMAS = reverse("cadastros:temas")


def textos(resposta):
    return [str(m) for m in get_messages(resposta.wsgi_request)]


class LoteFormadoresTests(ComoCoordenador, TestCase):
    URL = reverse("cadastros:inativar_formadores")

    def setUp(self):
        super().setUp()
        self.ana = Formador.objects.create(nome="Ana", inicio_servico=date(2025, 1, 10))
        self.bruno = Formador.objects.create(nome="Bruno", inicio_servico=date(2025, 1, 10))
        self.carla = Formador.objects.create(nome="Carla", inicio_servico=date(2025, 1, 10))

    def test_inativa_os_marcados_e_resume(self):
        resposta = self.client.post(self.URL, {"ids": [self.ana.pk, self.bruno.pk], "next": f"{FORMADORES}?ordem=nome"})
        self.assertRedirects(resposta, f"{FORMADORES}?ordem=nome", fetch_redirect_response=False)
        self.assertEqual(
            list(Formador.objects.order_by("nome").values_list("ativo", flat=True)), [False, False, True]
        )
        self.assertIn("2 formadores inativados.", textos(resposta))

    def test_um_so_no_singular(self):
        resposta = self.client.post(self.URL, {"ids": [self.ana.pk]})
        self.assertIn("1 formador inativado.", textos(resposta))

    def test_id_inexistente_e_lixo_nao_interrompem_o_lote(self):
        resposta = self.client.post(self.URL, {"ids": [self.ana.pk, 999_999, "abc"]})
        self.assertRedirects(resposta, FORMADORES, fetch_redirect_response=False)
        self.ana.refresh_from_db()
        self.assertFalse(self.ana.ativo)
        self.assertIn("1 formador inativado.", textos(resposta))
        self.assertIn("1 item não foi encontrado.", textos(resposta))

    def test_quem_ja_esta_inativo_vira_aviso(self):
        self.ana.ativo = False
        self.ana.save()
        resposta = self.client.post(self.URL, {"ids": [self.ana.pk, self.bruno.pk]})
        self.assertIn("1 formador inativado.", textos(resposta))
        self.assertIn("O formador “Ana” já está inativo.", textos(resposta))

    def test_lista_vazia_avisa_sem_mudar_nada(self):
        resposta = self.client.post(self.URL, {})
        self.assertRedirects(resposta, FORMADORES, fetch_redirect_response=False)
        self.assertEqual(textos(resposta), ["Nenhum item selecionado."])
        self.assertFalse(Formador.objects.filter(ativo=False).exists())

    def test_next_de_outro_site_e_ignorado(self):
        resposta = self.client.post(self.URL, {"ids": [self.ana.pk], "next": "https://exemplo.com/"})
        self.assertRedirects(resposta, FORMADORES, fetch_redirect_response=False)

    def test_get_nao_inativa(self):
        self.assertEqual(self.client.get(self.URL, {"ids": [self.ana.pk]}).status_code, 405)
        self.ana.refresh_from_db()
        self.assertTrue(self.ana.ativo)

    def test_tela_tem_a_barra_de_lote(self):
        resposta = self.client.get(FORMADORES)
        self.assertContains(resposta, "data-lote")
        self.assertContains(resposta, self.URL)
        self.assertContains(resposta, 'data-atalho="novo"')


class LotePerseverantesTests(ComoCoordenador, TestCase):
    URL = reverse("cadastros:inativar_perseverantes")

    def setUp(self):
        super().setUp()
        self.ciclo = Ciclo.objects.create(nome="Turma 2026", inicio=date(2026, 2, 1), fim=date(2026, 12, 1))
        self.ana = Perseverante.objects.create(nome="Ana", ciclo=self.ciclo)
        self.bia = Perseverante.objects.create(nome="Bia", ciclo=self.ciclo)

    def test_inativa_os_marcados_e_volta_para_a_turma(self):
        volta = f"{PERSEVERANTES}?ciclo={self.ciclo.pk}"
        resposta = self.client.post(self.URL, {"ids": [self.ana.pk, self.bia.pk], "next": volta})
        self.assertRedirects(resposta, volta, fetch_redirect_response=False)
        self.assertFalse(Perseverante.objects.filter(ativo=True).exists())
        self.assertIn("2 perseverantes inativados.", textos(resposta))

    def test_id_inexistente(self):
        resposta = self.client.post(self.URL, {"ids": [999_999]})
        self.assertIn("1 item não foi encontrado.", textos(resposta))
        self.assertEqual(Perseverante.objects.filter(ativo=True).count(), 2)

    def test_lista_vazia(self):
        resposta = self.client.post(self.URL, {"ids": []})
        self.assertEqual(textos(resposta), ["Nenhum item selecionado."])


class LoteIndicadosTests(ComoCoordenador, TestCase):
    URL = reverse("cadastros:excluir_indicados")

    def test_exclui_os_marcados_e_volta_com_o_filtro(self):
        rafa, thiago = Indicado.objects.create(nome="Rafa"), Indicado.objects.create(nome="Thiago")
        Indicado.objects.create(nome="Bia")
        volta = f"{INDICADOS}?busca=a"
        resposta = self.client.post(self.URL, {"ids": [rafa.pk, thiago.pk], "next": volta})
        self.assertRedirects(resposta, volta, fetch_redirect_response=False)
        self.assertEqual(list(Indicado.objects.values_list("nome", flat=True)), ["Bia"])
        self.assertIn("2 nomes removidos dos nomes para GP.", textos(resposta))

    def test_id_inexistente(self):
        Indicado.objects.create(nome="Rafa")
        self.assertIn("1 item não foi encontrado.", textos(self.client.post(self.URL, {"ids": [999_999]})))
        self.assertTrue(Indicado.objects.exists())

    def test_lista_vazia(self):
        self.assertEqual(textos(self.client.post(self.URL, {})), ["Nenhum item selecionado."])


class LoteSoDoCoordenadorTests(TestCase):
    def setUp(self):
        usuario = Usuario.objects.create_user(username="fabio", password="x", perfil=Usuario.Perfil.FORMADOR)
        self.client.force_login(usuario)
        self.formador = Formador.objects.create(nome="Ana", inicio_servico=date(2025, 1, 10))
        ciclo = Ciclo.objects.create(nome="Turma 2026", inicio=date(2026, 2, 1), fim=date(2026, 12, 1))
        self.perseverante = Perseverante.objects.create(nome="Bia", ciclo=ciclo)
        self.indicado = Indicado.objects.create(nome="Rafa")

    def test_formador_nao_usa_nenhum_lote(self):
        for nome, objeto in [
            ("inativar_formadores", self.formador),
            ("inativar_perseverantes", self.perseverante),
            ("excluir_indicados", self.indicado),
        ]:
            with self.subTest(nome):
                resposta = self.client.post(reverse(f"cadastros:{nome}"), {"ids": [objeto.pk]})
                self.assertEqual(resposta.status_code, 403)
        self.formador.refresh_from_db()
        self.perseverante.refresh_from_db()
        self.assertTrue(self.formador.ativo)
        self.assertTrue(self.perseverante.ativo)
        self.assertTrue(Indicado.objects.exists())

    def test_formador_ve_perseverantes_sem_caixas_de_selecao(self):
        resposta = self.client.get(PERSEVERANTES, {"ciclo": self.perseverante.ciclo_id})
        self.assertContains(resposta, "Bia")
        self.assertNotContains(resposta, "data-lote")


class EdicaoNaLinhaTests(ComoCoordenador, TestCase):
    def test_tema_salvo_na_linha_volta_para_a_lista_com_a_ordem(self):
        tema = Tema.objects.create(nome="Kerigma", tipo="apostila", rotulo="1")
        volta = f"{TEMAS}?ordem=-nome"
        resposta = self.client.post(
            reverse("cadastros:editar_tema", args=[tema.pk]),
            {"nome": "Querigma", "tipo": "apostila", "rotulo": "1", "next": volta},
        )
        self.assertRedirects(resposta, volta, fetch_redirect_response=False)
        tema.refresh_from_db()
        self.assertEqual(tema.nome, "Querigma")

    def test_formador_salvo_na_linha_mantem_inicio_e_usuario(self):
        usuario = Usuario.objects.create_user(username="ana", password="x", perfil=Usuario.Perfil.FORMADOR)
        formador = Formador.objects.create(nome="Ana", inicio_servico=date(2025, 1, 10), usuario=usuario)
        # Os campos que a linha mostra (nome, FF1, FF2) e os ocultos que ela repete como estão.
        resposta = self.client.post(
            reverse("cadastros:editar_formador", args=[formador.pk]),
            {"nome": "Ana Paula", "ff2": "on", "inicio_servico": "2025-01-10", "usuario_id": usuario.pk, "next": FORMADORES},
        )
        self.assertRedirects(resposta, FORMADORES, fetch_redirect_response=False)
        formador.refresh_from_db()
        self.assertEqual(
            (formador.nome, formador.ff1, formador.ff2, formador.inicio_servico, formador.usuario_id),
            ("Ana Paula", False, True, date(2025, 1, 10), usuario.pk),
        )

    def test_next_de_outro_site_volta_para_a_lista_padrao(self):
        tema = Tema.objects.create(nome="Kerigma", tipo="apostila")
        resposta = self.client.post(
            reverse("cadastros:editar_tema", args=[tema.pk]),
            {"nome": "Kerigma", "tipo": "opcional", "next": "//exemplo.com/"},
        )
        self.assertRedirects(resposta, TEMAS, fetch_redirect_response=False)

    def test_erro_na_linha_cai_na_pagina_de_edicao(self):
        Tema.objects.create(nome="Batismo", tipo="apostila")
        tema = Tema.objects.create(nome="Kerigma", tipo="apostila")
        resposta = self.client.post(
            reverse("cadastros:editar_tema", args=[tema.pk]),
            {"nome": "Batismo", "tipo": "apostila", "next": TEMAS},
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Já existe um tema com esse nome.")

    def test_listas_trazem_o_formulario_da_linha(self):
        tema = Tema.objects.create(nome="Kerigma", tipo="apostila")
        formador = Formador.objects.create(nome="Ana", inicio_servico=date(2025, 1, 10))
        resposta_temas = self.client.get(TEMAS)
        self.assertContains(resposta_temas, "data-linha-form")
        self.assertContains(resposta_temas, reverse("cadastros:editar_tema", args=[tema.pk]))
        resposta_formadores = self.client.get(FORMADORES)
        self.assertContains(resposta_formadores, f'id="f-formador-{formador.pk}"')
        self.assertContains(resposta_formadores, 'name="inicio_servico" value="2025-01-10"')


class TelasVaziasTests(ComoCoordenador, TestCase):
    def test_primeiro_uso_convida_a_cadastrar(self):
        for url, titulo, acao in [
            (FORMADORES, "Nenhum formador cadastrado", "Cadastre o primeiro formador"),
            (TEMAS, "Nenhum tema cadastrado", "Cadastre o primeiro tema"),
            (reverse("cadastros:ciclos"), "Nenhuma turma cadastrada", "Abra a primeira turma"),
            (INDICADOS, "Nenhum nome ainda", "Adicione o primeiro nome"),
        ]:
            with self.subTest(url):
                resposta = self.client.get(url)
                self.assertContains(resposta, "vazio-tela")
                self.assertContains(resposta, titulo)
                self.assertContains(resposta, acao)
                self.assertNotContains(resposta, "vazio-tela filtro")

    def test_perseverantes_sem_turma_manda_abrir_turma(self):
        resposta = self.client.get(PERSEVERANTES)
        self.assertContains(resposta, "Nenhuma turma cadastrada")
        self.assertContains(resposta, reverse("cadastros:ciclos"))

    def test_turma_sem_perseverantes_convida_a_cadastrar(self):
        ciclo = Ciclo.objects.create(nome="Turma 2026", inicio=date(2026, 2, 1), fim=date(2026, 12, 1))
        resposta = self.client.get(PERSEVERANTES, {"ciclo": ciclo.pk})
        self.assertContains(resposta, "Nenhum perseverante nesta turma")
        self.assertContains(resposta, "Cadastre o primeiro perseverante")

    def test_filtro_sem_resultado_oferece_limpar_mantendo_a_ordem(self):
        Indicado.objects.create(nome="Rafa")
        resposta = self.client.get(INDICADOS, {"busca": "zzz", "ordem": "-nome"})
        self.assertContains(resposta, "vazio-tela filtro")
        self.assertContains(resposta, "Nenhum resultado para este filtro")
        self.assertContains(resposta, f'href="{INDICADOS}?ordem=-nome">Limpar filtro')
        self.assertNotContains(resposta, "Adicione o primeiro nome")

    def test_campo_de_busca_tem_atalho(self):
        Indicado.objects.create(nome="Rafa")
        self.assertContains(self.client.get(INDICADOS), 'data-atalho="busca"')

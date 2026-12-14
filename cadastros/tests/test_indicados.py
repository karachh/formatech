"""Nomes para GP: pessoas que talvez sejam convidadas para a perseverança."""
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from acesso.models import Usuario
from cadastros import services
from cadastros.models import Indicado
from cadastros.tests.test_tela_ciclos import ComoCoordenador

URL = reverse("cadastros:indicados")


class FiltroDeEncontroTests(SimpleTestCase):
    def test_fez_e_nao_fez(self):
        self.assertEqual(services.filtro_de_encontro("ruah"), ("ruah", True))
        self.assertEqual(services.filtro_de_encontro("-ruah"), ("ruah", False))

    def test_valor_desconhecido_nao_filtra(self):
        self.assertEqual(services.filtro_de_encontro("nome"), ("", True))
        self.assertEqual(services.filtro_de_encontro(None), ("", True))


class ServicoIndicadoTests(TestCase):
    def test_cadastrar_limpa_espacos_e_marca_os_encontros(self):
        indicado = services.cadastrar_indicado("  Rafa  ", observacoes=" irmã da Bia ", ignis=True, solis=True)
        self.assertEqual((indicado.nome, indicado.observacoes), ("Rafa", "irmã da Bia"))
        self.assertEqual([fez for _, _, fez in indicado.encontros], [True, False, False, True])

    def test_editar_desmarca_o_que_nao_veio(self):
        indicado = services.cadastrar_indicado("Rafa", ignis=True, ruah=True)
        services.editar_indicado(indicado.pk, "Rafaela", ruah=True)
        indicado.refresh_from_db()
        self.assertEqual((indicado.nome, indicado.ignis, indicado.ruah), ("Rafaela", False, True))

    def test_listar_filtra_por_nome_e_por_encontro(self):
        services.cadastrar_indicado("Rafa", ruah=True)
        services.cadastrar_indicado("Thiago")
        self.assertEqual([i.nome for i in services.listar_indicados(encontro="ruah")], ["Rafa"])
        self.assertEqual([i.nome for i in services.listar_indicados(encontro="-ruah")], ["Thiago"])
        self.assertEqual([i.nome for i in services.listar_indicados(busca="thi")], ["Thiago"])


class TelaIndicadosTests(ComoCoordenador, TestCase):
    def test_lista_vazia(self):
        self.assertContains(self.client.get(URL), "Nenhum nome ainda")

    def test_adicionar_mostra_na_lista(self):
        resposta = self.client.post(URL, {"nome": "Rafa", "ruah": "on", "observacoes": "veio no RUAH"}, follow=True)
        self.assertContains(resposta, "“Rafa” adicionado aos nomes para GP.")
        self.assertTrue(Indicado.objects.get(nome="Rafa").ruah)

    def test_salvar_a_linha_volta_com_o_mesmo_filtro(self):
        indicado = Indicado.objects.create(nome="Rafa")
        url = reverse("cadastros:editar_indicado", args=[indicado.pk])
        resposta = self.client.post(url, {"nome": "Rafa", "solis": "on", "consulta": "encontro=-ruah&ordem=nome"})
        self.assertRedirects(resposta, f"{URL}?encontro=-ruah&ordem=nome", fetch_redirect_response=False)
        indicado.refresh_from_db()
        self.assertTrue(indicado.solis)

    def test_remover(self):
        indicado = Indicado.objects.create(nome="Rafa")
        self.client.post(reverse("cadastros:excluir_indicado", args=[indicado.pk]))
        self.assertFalse(Indicado.objects.exists())

    def test_ordenar_pela_coluna(self):
        for nome in ["bruna", "Álvaro", "Camila"]:
            Indicado.objects.create(nome=nome)
        nomes = [i.nome for i in self.client.get(URL, {"ordem": "-nome"}).context["indicados"]]
        self.assertEqual(nomes, ["Camila", "bruna", "Álvaro"])

    def test_filtro_sem_resultado(self):
        Indicado.objects.create(nome="Rafa")
        self.assertContains(self.client.get(URL, {"encontro": "ignis"}), "Nenhum resultado para este filtro")


class TelaIndicadosDoFormadorTests(TestCase):
    def setUp(self):
        formador = Usuario.objects.create_user(username="ana", password="x", perfil=Usuario.Perfil.FORMADOR)
        self.client.force_login(formador)
        self.rafa = Indicado.objects.create(nome="Rafa", ruah=True, observacoes="veio no RUAH")

    def test_formador_ve_a_lista_sem_editar(self):
        resposta = self.client.get(URL)
        self.assertContains(resposta, "veio no RUAH")
        self.assertNotContains(resposta, reverse("cadastros:excluir_indicado", args=[self.rafa.pk]))

    def test_formador_adiciona_nome(self):
        resposta = self.client.post(URL, {"nome": "Bia", "solis": "on"}, follow=True)
        self.assertContains(resposta, "“Bia” adicionado aos nomes para GP.")
        self.assertTrue(Indicado.objects.get(nome="Bia").solis)

    def test_formador_nao_edita_nem_exclui(self):
        url = reverse("cadastros:editar_indicado", args=[self.rafa.pk])
        self.assertEqual(self.client.post(url, {"nome": "Outro"}).status_code, 403)
        self.assertEqual(self.client.post(reverse("cadastros:excluir_indicado", args=[self.rafa.pk])).status_code, 403)

    def test_menu_do_formador_tem_nomes_para_gp(self):
        self.assertContains(self.client.get(reverse("acesso:home")), URL)

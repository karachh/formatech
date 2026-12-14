"""Nomes para GP: pessoas que talvez sejam convidadas para a perseverança."""
from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from acesso.models import Usuario
from cadastros import services
from cadastros.models import Ciclo, Indicado, Perseverante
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

    def test_guarda_o_whatsapp_sem_espacos_nas_pontas(self):
        indicado = services.cadastrar_indicado("Rafa", whatsapp=" (11) 91234-5678 ")
        services.editar_indicado(indicado.pk, "Rafa", whatsapp=indicado.whatsapp)
        indicado.refresh_from_db()
        self.assertEqual(indicado.whatsapp, "(11) 91234-5678")

    def test_listar_filtra_por_nome_e_por_encontro(self):
        services.cadastrar_indicado("Rafa", ruah=True)
        services.cadastrar_indicado("Thiago")
        self.assertEqual([i.nome for i in services.listar_indicados(encontro="ruah")], ["Rafa"])
        self.assertEqual([i.nome for i in services.listar_indicados(encontro="-ruah")], ["Thiago"])
        self.assertEqual([i.nome for i in services.listar_indicados(busca="thi")], ["Thiago"])


class TornarPerseveranteTests(TestCase):
    HOJE = date(2026, 6, 10)

    def test_entra_na_turma_de_hoje_e_sai_da_lista(self):
        turma = Ciclo.objects.create(nome="2026", inicio=date(2026, 2, 1), fim=date(2026, 11, 30))
        rafa = Indicado.objects.create(nome="Rafa", whatsapp="11912345678", observacoes="irmã da Bia")
        perseverante = services.tornar_perseverante(rafa.pk, self.HOJE)
        perseverante.refresh_from_db()
        self.assertEqual((perseverante.nome, perseverante.ciclo), ("Rafa", turma))
        # O WhatsApp vai junto; as observações do perseverante começam vazias.
        self.assertEqual((perseverante.whatsapp, perseverante.observacoes), ("11912345678", ""))
        self.assertFalse(Indicado.objects.exists())

    def test_sem_turma_hoje_vai_para_a_proxima_aberta(self):
        Ciclo.objects.create(nome="2025", inicio=date(2025, 2, 1), fim=date(2025, 11, 30))
        Ciclo.objects.create(nome="2028", inicio=date(2028, 2, 1), fim=date(2028, 11, 30))
        proxima = Ciclo.objects.create(nome="2027", inicio=date(2027, 2, 1), fim=date(2027, 11, 30))
        rafa = Indicado.objects.create(nome="Rafa")
        self.assertEqual(services.tornar_perseverante(rafa.pk, self.HOJE).ciclo, proxima)

    def test_sem_turma_para_receber_recusa_e_mantem_o_nome(self):
        rafa = Indicado.objects.create(nome="Rafa")
        with self.assertRaises(ValidationError):
            services.tornar_perseverante(rafa.pk, self.HOJE)
        self.assertTrue(Indicado.objects.exists())
        self.assertFalse(Perseverante.objects.exists())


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

    def test_salvar_sozinho_responde_json_sem_redirecionar(self):
        indicado = Indicado.objects.create(nome="Rafa")
        url = reverse("cadastros:editar_indicado", args=[indicado.pk])
        resposta = self.client.post(url, {"nome": "Rafa", "ruah": "on", "whatsapp": "11912345678"}, headers={"X-Autosalvar": "1"})
        self.assertEqual(resposta.json(), {"ok": True, "erro": None})
        indicado.refresh_from_db()
        self.assertEqual((indicado.ruah, indicado.whatsapp), (True, "11912345678"))

    def test_salvar_sozinho_com_nome_vazio_devolve_o_erro(self):
        indicado = Indicado.objects.create(nome="Rafa")
        url = reverse("cadastros:editar_indicado", args=[indicado.pk])
        resposta = self.client.post(url, {"nome": ""}, headers={"X-Autosalvar": "1"})
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.json()["erro"], "O nome não pode ficar em branco.")

    def test_tornar_perseverante_pela_tela(self):
        hoje = timezone.localdate()
        Ciclo.objects.create(nome="Atual", inicio=hoje - timedelta(days=30), fim=hoje + timedelta(days=30))
        indicado = Indicado.objects.create(nome="Rafa")
        resposta = self.client.post(reverse("cadastros:tornar_perseverante", args=[indicado.pk]), follow=True)
        self.assertContains(resposta, "“Rafa” agora é perseverante da turma “Atual”.")
        self.assertTrue(Perseverante.objects.filter(nome="Rafa").exists())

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
        self.assertEqual(self.client.post(reverse("cadastros:tornar_perseverante", args=[self.rafa.pk])).status_code, 403)

    def test_menu_do_formador_tem_nomes_para_gp(self):
        self.assertContains(self.client.get(reverse("acesso:home")), URL)

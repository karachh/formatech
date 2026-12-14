from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from acesso.models import Usuario
from cadastros import services
from cadastros.models import Tema
from cadastros.tests.test_tela_ciclos import ComoCoordenador

URL = reverse("cadastros:temas")


class ServicoTemasTests(TestCase):
    def test_cadastra_tema_de_apostila_com_rotulo(self):
        tema = services.cadastrar_tema("  Kerigma  ", "apostila", "1")
        self.assertEqual((tema.nome, tema.tipo, tema.rotulo), ("Kerigma", "apostila", "1"))

    def test_cadastra_tema_opcional_sem_rotulo(self):
        tema = services.cadastrar_tema("Convidado", "opcional")
        self.assertEqual((tema.tipo, tema.rotulo), ("opcional", ""))

    def test_tipo_invalido_e_recusado(self):
        with self.assertRaises(ValidationError):
            services.cadastrar_tema("X", "inexistente")

    def test_nome_repetido_e_recusado(self):
        services.cadastrar_tema("Kerigma", "apostila")
        with self.assertRaises(ValidationError) as erro:
            services.cadastrar_tema("Kerigma", "opcional")
        self.assertIn("Já existe um tema com esse nome.", erro.exception.messages)

    def test_editar_altera_a_classificacao(self):
        tema = services.cadastrar_tema("Kerigma", "apostila", "1")
        services.editar_tema(tema.pk, "Kerigma", "opcional", "")
        tema.refresh_from_db()
        self.assertEqual(tema.tipo, "opcional")

    def test_carga_nao_duplica(self):
        linhas = [{"nome": "A", "tipo": "apostila", "rotulo": "1"}, {"nome": "B", "tipo": "opcional", "rotulo": ""}]
        self.assertEqual(services.carregar_temas(linhas), 2)
        self.assertEqual(services.carregar_temas(linhas), 0)
        self.assertEqual(Tema.objects.count(), 2)


class TelaTemasTests(ComoCoordenador, TestCase):
    def postar(self, nome="Kerigma", tipo="apostila", rotulo="1"):
        return self.client.post(URL, {"nome": nome, "tipo": tipo, "rotulo": rotulo}, follow=True)

    def test_lista_vazia(self):
        self.assertContains(self.client.get(URL), "Nenhum tema cadastrado")

    # O tema cadastrado com a classificação aparece na lista

    def test_cadastrar_mostra_o_tema_na_lista(self):
        resposta = self.postar()
        self.assertRedirects(resposta, URL)
        self.assertContains(resposta, "Tema “Kerigma” cadastrado.")
        self.assertContains(resposta, "<td>Kerigma</td><td>Apostila</td><td>1</td>", html=True)
        self.assertContains(resposta, '<span class="grupo-nome" id="t-grupo-1">Apostila 1</span>', html=True)

    def test_tema_opcional_aparece_como_opcional(self):
        resposta = self.postar(nome="Convidado", tipo="opcional", rotulo="")
        self.assertContains(resposta, "<td>Opcional</td>", html=True)
        self.assertContains(resposta, ">Temas livres</span>")

    def test_nome_repetido_mostra_erro(self):
        self.postar()
        resposta = self.postar()
        self.assertContains(resposta, "Já existe um tema com esse nome.")
        self.assertEqual(Tema.objects.count(), 1)

    def test_editar_salva_e_volta_para_a_lista(self):
        tema = services.cadastrar_tema("Kerigma", "apostila", "1")
        url = reverse("cadastros:editar_tema", args=[tema.pk])
        resposta = self.client.post(url, {"nome": "Kerigma", "tipo": "opcional", "rotulo": ""}, follow=True)
        self.assertRedirects(resposta, URL)
        tema.refresh_from_db()
        self.assertEqual(tema.tipo, "opcional")

    def test_lista_vem_na_ordem_da_apostila(self):
        services.cadastrar_tema("Convidado", "opcional")
        services.cadastrar_tema("Batismo", "apostila", "2")
        services.cadastrar_tema("Kerigma", "apostila", "1")
        resposta = self.client.get(URL)
        self.assertEqual([t.nome for t in resposta.context["temas"]], ["Kerigma", "Batismo", "Convidado"])
        self.assertEqual(resposta.context["ordem_aplicada"], "rotulo")

    def test_tema_inexistente_da_404(self):
        self.assertEqual(self.client.get(reverse("cadastros:editar_tema", args=[999_999])).status_code, 404)


class PermissaoTemasTests(TestCase):
    def test_anonimo_vai_para_o_login(self):
        self.assertEqual(self.client.get(URL).status_code, 302)

    def test_formador_recebe_403(self):
        formador = Usuario.objects.create_user(username="form", password="x", perfil=Usuario.Perfil.FORMADOR)
        self.client.force_login(formador)
        self.assertEqual(self.client.get(URL).status_code, 403)


class AgruparTemasTests(SimpleTestCase):
    def tema(self, nome, rotulo="", tipo=Tema.Tipo.APOSTILA):
        return Tema(nome=nome, rotulo=rotulo, tipo=tipo)

    def test_uma_apostila_por_rotulo_em_ordem_numerica_e_livres_no_fim(self):
        temas = [self.tema("B", "10"), self.tema("Livre", tipo=Tema.Tipo.OPCIONAL), self.tema("A", "2"), self.tema("C", "2")]
        grupos = services.agrupar_temas_por_apostila(temas)
        self.assertEqual([titulo for titulo, _ in grupos], ["Apostila 2", "Apostila 10", "Temas livres"])
        self.assertEqual([t.nome for t in grupos[0][1]], ["A", "C"])

    def test_apostila_sem_rotulo_fica_depois_das_numeradas(self):
        grupos = services.agrupar_temas_por_apostila([self.tema("Sem", ""), self.tema("Um", "1")])
        self.assertEqual([titulo for titulo, _ in grupos], ["Apostila 1", "Apostila sem número"])

    def test_sem_livres_nao_cria_o_grupo(self):
        self.assertEqual([t for t, _ in services.agrupar_temas_por_apostila([self.tema("Um", "1")])], ["Apostila 1"])

    def test_lista_vazia(self):
        self.assertEqual(services.agrupar_temas_por_apostila([]), [])


class ExcluirTemaTests(ComoCoordenador, TestCase):
    def setUp(self):
        super().setUp()
        self.tema = Tema.objects.create(nome="Kerigma", tipo=Tema.Tipo.APOSTILA)

    def excluir(self):
        return self.client.post(reverse("cadastros:excluir_tema", args=[self.tema.pk]), follow=True)

    def test_exclui_tema_sem_formacao(self):
        self.assertContains(self.excluir(), "Tema “Kerigma” excluído.")
        self.assertFalse(Tema.objects.filter(pk=self.tema.pk).exists())

    def test_tema_no_cronograma_nao_e_excluido(self):
        from datetime import date

        from cronograma.models import Formacao

        Formacao.objects.create(data=date(2026, 3, 1), tema=self.tema)
        self.assertContains(self.excluir(), "já está em formações do cronograma")
        self.assertTrue(Tema.objects.filter(pk=self.tema.pk).exists())

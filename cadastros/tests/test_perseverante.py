from datetime import date
from unittest import mock

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from acesso.models import Usuario
from cadastros import repositories, services
from cadastros.models import Ciclo, Perseverante
from cadastros.tests.test_tela_ciclos import ComoCoordenador

URL = reverse("cadastros:perseverantes")


class ModeloPerseveranteTests(TestCase):
    def setUp(self):
        self.ciclo = Ciclo.objects.create(
            nome="Perseverança 2025",
            inicio=date(2025, 2, 1),
            fim=date(2025, 12, 15),
        )

    def test_perseverante_pertence_ao_ciclo_e_comeca_ativo(self):
        participante = Perseverante.objects.create(nome="Ana", ciclo=self.ciclo)

        self.assertEqual(participante.ciclo, self.ciclo)
        self.assertTrue(participante.ativo)
        self.assertIsNotNone(participante.criado_em)
        self.assertIsNotNone(participante.atualizado_em)


class RepositorioPerseveranteTests(TestCase):
    def setUp(self):
        self.ciclo_a = Ciclo.objects.create(
            nome="Perseverança 2025",
            inicio=date(2025, 2, 1),
            fim=date(2025, 12, 15),
        )
        self.ciclo_b = Ciclo.objects.create(
            nome="Perseverança 2026",
            inicio=date(2026, 2, 1),
            fim=date(2026, 12, 15),
        )
        self.ativo = Perseverante.objects.create(nome="Ana", ciclo=self.ciclo_a)
        self.inativo = Perseverante.objects.create(
            nome="Bruna", ciclo=self.ciclo_a, ativo=False
        )
        self.outro_ciclo = Perseverante.objects.create(nome="Carla", ciclo=self.ciclo_b)

    def test_lista_por_ciclo_inclui_ativos_e_inativos(self):
        self.assertEqual(
            repositories.listar_perseverantes(self.ciclo_a.pk),
            [self.ativo, self.inativo],
        )

    def test_lista_nao_inclui_outros_ciclos(self):
        self.assertEqual(
            repositories.listar_perseverantes(self.ciclo_a.pk),
            [self.ativo, self.inativo],
        )
        self.assertEqual(
            repositories.listar_perseverantes(self.ciclo_b.pk),
            [self.outro_ciclo],
        )

    def test_lista_somente_ativos_do_ciclo(self):
        self.assertEqual(
            repositories.listar_perseverantes_ativos(self.ciclo_a.pk),
            [self.ativo],
        )

    def test_busca_por_id_e_levanta_quando_nao_existe(self):
        self.assertEqual(repositories.buscar_perseverante(self.ativo.pk), self.ativo)
        with self.assertRaises(Perseverante.DoesNotExist):
            repositories.buscar_perseverante(999_999)

    def test_salva_perseverante(self):
        participante = Perseverante(nome="Dani", ciclo=self.ciclo_a)
        repositories.salvar_perseverante(participante)
        self.assertIsNotNone(participante.pk)

    def test_inativa_sem_apagar_o_registro(self):
        repositories.inativar_perseverante(self.ativo)
        self.ativo.refresh_from_db()
        self.assertFalse(self.ativo.ativo)
        self.assertTrue(Perseverante.objects.filter(pk=self.ativo.pk).exists())

    def test_ativa_de_novo(self):
        self.ativo.ativo = False
        self.ativo.save()
        repositories.ativar_perseverante(self.ativo)
        self.ativo.refresh_from_db()
        self.assertTrue(self.ativo.ativo)

    def test_exclui_apagando_o_registro(self):
        repositories.excluir_perseverante(self.ativo)
        self.assertFalse(Perseverante.objects.filter(nome="Ana").exists())
        self.assertTrue(Ciclo.objects.filter(pk=self.ciclo_a.pk).exists())


class ServicoPerseveranteTests(SimpleTestCase):
    @mock.patch(
        "cadastros.services.repositories.salvar_perseverante",
        side_effect=lambda participante: participante,
    )
    @mock.patch("cadastros.services.repositories.buscar_ciclo")
    def test_cadastra_com_ciclo_e_ativo(self, buscar_ciclo, salvar):
        ciclo = Ciclo(pk=1, nome="2025", inicio=date(2025, 2, 1), fim=date(2025, 12, 15))
        buscar_ciclo.return_value = ciclo

        participante = services.cadastrar_perseverante("  Ana  ", "1")

        buscar_ciclo.assert_called_once_with("1")
        salvar.assert_called_once_with(participante)
        self.assertEqual(participante.nome, "Ana")
        self.assertEqual(participante.ciclo, ciclo)
        self.assertTrue(participante.ativo)

    @mock.patch("cadastros.services.repositories.buscar_ciclo")
    def test_ciclo_inexistente_e_convertido_em_validacao(self, buscar_ciclo):
        buscar_ciclo.side_effect = Ciclo.DoesNotExist

        with self.assertRaises(ValidationError) as erro:
            services.cadastrar_perseverante("Ana", "99")

        self.assertIn("ciclo_id", erro.exception.message_dict)

    @mock.patch("cadastros.services.repositories.salvar_perseverante")
    @mock.patch("cadastros.services.repositories.buscar_ciclo")
    def test_nome_vazio_nao_e_salvo(self, buscar_ciclo, salvar):
        buscar_ciclo.return_value = Ciclo(
            pk=1,
            nome="2025",
            inicio=date(2025, 2, 1),
            fim=date(2025, 12, 15),
        )

        with self.assertRaises(ValidationError) as erro:
            services.cadastrar_perseverante("  ", "1")

        self.assertIn("nome", erro.exception.message_dict)
        salvar.assert_not_called()

    @mock.patch(
        "cadastros.services.repositories.salvar_perseverante",
        side_effect=lambda participante: participante,
    )
    @mock.patch("cadastros.services.repositories.buscar_ciclo")
    @mock.patch("cadastros.services.repositories.buscar_perseverante")
    def test_edita_nome_e_ciclo_sem_reativar(self, buscar, buscar_ciclo, salvar):
        ciclo_atual = Ciclo(pk=1, nome="2025", inicio=date(2025, 2, 1), fim=date(2025, 12, 15))
        novo_ciclo = Ciclo(pk=2, nome="2026", inicio=date(2026, 2, 1), fim=date(2026, 12, 15))
        participante = Perseverante(pk=3, nome="Ana", ciclo=ciclo_atual, ativo=False)
        buscar.return_value = participante
        buscar_ciclo.return_value = novo_ciclo

        editado = services.editar_perseverante(3, "Ana Silva", "2", whatsapp=" 11912345678 ", observacoes=" chega tarde ")

        salvar.assert_called_once_with(participante)
        self.assertEqual(editado.nome, "Ana Silva")
        self.assertEqual((editado.whatsapp, editado.observacoes), ("11912345678", "chega tarde"))
        self.assertEqual(editado.ciclo, novo_ciclo)
        self.assertFalse(editado.ativo)

    @mock.patch(
        "cadastros.services.repositories.inativar_perseverante",
        side_effect=lambda participante: setattr(participante, "ativo", False) or participante,
    )
    @mock.patch("cadastros.services.repositories.buscar_perseverante")
    def test_inativa(self, buscar, inativar):
        participante = Perseverante(
            pk=3,
            nome="Ana",
            ciclo_id=1,
            ativo=True,
        )
        buscar.return_value = participante

        resultado = services.inativar_perseverante(3)

        inativar.assert_called_once_with(participante)
        self.assertFalse(resultado.ativo)

    @mock.patch("cadastros.services.repositories.inativar_perseverante")
    @mock.patch("cadastros.services.repositories.buscar_perseverante")
    def test_nao_inativa_novamente(self, buscar, inativar):
        buscar.return_value = Perseverante(
            pk=3,
            nome="Ana",
            ciclo_id=1,
            ativo=False,
        )

        with self.assertRaises(ValidationError):
            services.inativar_perseverante(3)

        inativar.assert_not_called()

    @mock.patch(
        "cadastros.services.repositories.ativar_perseverante",
        side_effect=lambda participante: setattr(participante, "ativo", True) or participante,
    )
    @mock.patch("cadastros.services.repositories.buscar_perseverante")
    def test_ativa_quem_esta_inativo(self, buscar, ativar):
        participante = Perseverante(pk=3, nome="Ana", ciclo_id=1, ativo=False)
        buscar.return_value = participante

        resultado = services.ativar_perseverante(3)

        ativar.assert_called_once_with(participante)
        self.assertTrue(resultado.ativo)

    @mock.patch("cadastros.services.repositories.ativar_perseverante")
    @mock.patch("cadastros.services.repositories.buscar_perseverante")
    def test_nao_ativa_quem_ja_esta_ativo(self, buscar, ativar):
        buscar.return_value = Perseverante(pk=3, nome="Ana", ciclo_id=1, ativo=True)

        with self.assertRaisesMessage(ValidationError, "já está ativo"):
            services.ativar_perseverante(3)

        ativar.assert_not_called()

    @mock.patch("cadastros.services.repositories.excluir_perseverante")
    @mock.patch("cadastros.services.repositories.buscar_perseverante")
    def test_exclui_ativo_ou_inativo(self, buscar, excluir):
        for ativo in (True, False):
            with self.subTest(ativo=ativo):
                excluir.reset_mock()
                participante = Perseverante(pk=3, nome="Ana", ciclo_id=1, ativo=ativo)
                buscar.return_value = participante

                resultado = services.excluir_perseverante(3)

                excluir.assert_called_once_with(participante)
                self.assertEqual(resultado.ciclo_id, 1)

    @mock.patch("cadastros.services.repositories.excluir_perseverante")
    @mock.patch("cadastros.services.repositories.buscar_perseverante")
    def test_excluir_inexistente_propaga_does_not_exist(self, buscar, excluir):
        buscar.side_effect = Perseverante.DoesNotExist

        with self.assertRaises(Perseverante.DoesNotExist):
            services.excluir_perseverante(999)

        excluir.assert_not_called()


class TelaPerseverantesTests(ComoCoordenador, TestCase):
    def setUp(self):
        super().setUp()
        self.ciclo = Ciclo.objects.create(
            nome="Perseverança 2025",
            inicio=date(2025, 2, 1),
            fim=date(2025, 12, 15),
        )
        self.outro_ciclo = Ciclo.objects.create(
            nome="Perseverança 2026",
            inicio=date(2026, 2, 1),
            fim=date(2026, 12, 15),
        )

    def postar(self, nome="Ana", ciclo_id=None):
        return self.client.post(
            URL,
            {"nome": nome, "ciclo_id": ciclo_id or self.ciclo.pk},
            follow=True,
        )

    def test_cadastro_cria_ativo_e_volta_filtrado_no_ciclo(self):
        resposta = self.postar()

        self.assertRedirects(resposta, f"{URL}?ciclo={self.ciclo.pk}")
        self.assertContains(resposta, "Perseverante “Ana” cadastrado.")
        participante = Perseverante.objects.get(nome="Ana")
        self.assertEqual(participante.ciclo, self.ciclo)
        self.assertTrue(participante.ativo)

    def test_lista_filtra_por_ciclo_e_mostra_situacao(self):
        ativo = Perseverante.objects.create(nome="Ana", ciclo=self.ciclo)
        inativo = Perseverante.objects.create(nome="Bia", ciclo=self.ciclo, ativo=False)
        outro = Perseverante.objects.create(nome="Clara", ciclo=self.outro_ciclo)

        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk})

        self.assertContains(resposta, ativo.nome)
        self.assertContains(resposta, inativo.nome)
        self.assertContains(resposta, "Ativo")
        self.assertContains(resposta, "Inativo")
        self.assertNotContains(resposta, outro.nome)

    def test_sem_escolha_abre_na_turma_em_andamento(self):
        Perseverante.objects.create(nome="Ana", ciclo=self.ciclo)
        Perseverante.objects.create(nome="Clara", ciclo=self.outro_ciclo)

        with mock.patch("cadastros.views.timezone.localdate", return_value=date(2025, 6, 1)):
            resposta = self.client.get(URL)

        self.assertEqual(resposta.context["ciclo"], self.ciclo)
        self.assertEqual(resposta.context["form"]["ciclo_id"].value(), self.ciclo.pk)
        self.assertContains(resposta, "Ana")
        self.assertNotContains(resposta, "Clara")

    def test_escolher_outra_turma_prevalece_sobre_a_em_andamento(self):
        with mock.patch("cadastros.views.timezone.localdate", return_value=date(2025, 6, 1)):
            resposta = self.client.get(URL, {"ciclo": self.outro_ciclo.pk})

        self.assertEqual(resposta.context["ciclo"], self.outro_ciclo)
        self.assertEqual(resposta.context["form"]["ciclo_id"].value(), self.outro_ciclo.pk)

    def test_sem_turma_em_andamento_abre_sem_filtro(self):
        with mock.patch("cadastros.views.timezone.localdate", return_value=date(2030, 1, 1)):
            resposta = self.client.get(URL)

        self.assertIsNone(resposta.context["ciclo"])

    def test_edicao_altera_nome_e_ciclo(self):
        participante = Perseverante.objects.create(nome="Ana", ciclo=self.ciclo)
        url = reverse("cadastros:editar_perseverante", args=[participante.pk])

        resposta = self.client.post(
            url,
            {"nome": "Ana Silva", "ciclo_id": self.outro_ciclo.pk},
            follow=True,
        )

        self.assertRedirects(resposta, f"{URL}?ciclo={self.outro_ciclo.pk}")
        participante.refresh_from_db()
        self.assertEqual(participante.nome, "Ana Silva")
        self.assertEqual(participante.ciclo, self.outro_ciclo)

    def test_inativacao_post_preserva_registro(self):
        participante = Perseverante.objects.create(nome="Ana", ciclo=self.ciclo)
        url = reverse("cadastros:inativar_perseverante", args=[participante.pk])

        resposta = self.client.post(url, follow=True)

        self.assertRedirects(resposta, f"{URL}?ciclo={self.ciclo.pk}")
        self.assertContains(resposta, "Perseverante “Ana” inativado.")
        participante.refresh_from_db()
        self.assertFalse(participante.ativo)
        self.assertTrue(Perseverante.objects.filter(pk=participante.pk).exists())

    def test_inativar_quem_ja_esta_inativo_avisa_e_volta_para_a_lista(self):
        participante = Perseverante.objects.create(nome="Ana", ciclo=self.ciclo, ativo=False)
        url = reverse("cadastros:inativar_perseverante", args=[participante.pk])

        resposta = self.client.post(url, follow=True)

        self.assertRedirects(resposta, f"{URL}?ciclo={self.ciclo.pk}")
        self.assertContains(resposta, "já está inativo")

    def test_get_nao_inativa(self):
        participante = Perseverante.objects.create(nome="Ana", ciclo=self.ciclo)
        url = reverse("cadastros:inativar_perseverante", args=[participante.pk])

        self.assertEqual(self.client.get(url).status_code, 405)
        participante.refresh_from_db()
        self.assertTrue(participante.ativo)

    def test_ativar_post_devolve_o_perseverante_a_presenca(self):
        participante = Perseverante.objects.create(nome="Ana", ciclo=self.ciclo, ativo=False)
        url = reverse("cadastros:ativar_perseverante", args=[participante.pk])

        resposta = self.client.post(url, follow=True)

        self.assertRedirects(resposta, f"{URL}?ciclo={self.ciclo.pk}")
        self.assertContains(resposta, "Perseverante “Ana” ativado.")
        participante.refresh_from_db()
        self.assertTrue(participante.ativo)
        # A lista de presença é feita dos ativos da turma.
        self.assertIn(participante, services.listar_perseverantes_ativos(self.ciclo.pk))

    def test_ativar_pela_tela_de_editar_volta_para_ela(self):
        participante = Perseverante.objects.create(nome="Ana", ciclo=self.ciclo, ativo=False)
        editar = reverse("cadastros:editar_perseverante", args=[participante.pk])

        resposta = self.client.post(reverse("cadastros:ativar_perseverante", args=[participante.pk]), {"next": editar})

        self.assertRedirects(resposta, editar)

    def test_ativar_quem_ja_esta_ativo_avisa_e_volta_para_a_lista(self):
        participante = Perseverante.objects.create(nome="Ana", ciclo=self.ciclo)
        url = reverse("cadastros:ativar_perseverante", args=[participante.pk])

        resposta = self.client.post(url, follow=True)

        self.assertRedirects(resposta, f"{URL}?ciclo={self.ciclo.pk}")
        self.assertContains(resposta, "já está ativo")

    def test_get_nao_ativa(self):
        participante = Perseverante.objects.create(nome="Ana", ciclo=self.ciclo, ativo=False)
        url = reverse("cadastros:ativar_perseverante", args=[participante.pk])

        self.assertEqual(self.client.get(url).status_code, 405)
        participante.refresh_from_db()
        self.assertFalse(participante.ativo)

    def test_ativar_perseverante_inexistente_da_404(self):
        url = reverse("cadastros:ativar_perseverante", args=[999_999])
        self.assertEqual(self.client.post(url).status_code, 404)

    def test_botao_ativar_so_no_inativo(self):
        ativo = Perseverante.objects.create(nome="Ana", ciclo=self.ciclo)
        inativo = Perseverante.objects.create(nome="Bia", ciclo=self.ciclo, ativo=False)

        lista = self.client.get(URL, {"ciclo": self.ciclo.pk})

        self.assertContains(lista, reverse("cadastros:ativar_perseverante", args=[inativo.pk]))
        self.assertNotContains(lista, reverse("cadastros:ativar_perseverante", args=[ativo.pk]))
        edicao = self.client.get(reverse("cadastros:editar_perseverante", args=[inativo.pk]))
        self.assertContains(edicao, reverse("cadastros:ativar_perseverante", args=[inativo.pk]))
        edicao_ativo = self.client.get(reverse("cadastros:editar_perseverante", args=[ativo.pk]))
        self.assertNotContains(edicao_ativo, reverse("cadastros:ativar_perseverante", args=[ativo.pk]))

    def test_lista_sem_o_aviso_do_lgpd_e_com_o_botao_de_excluir(self):
        Perseverante.objects.create(nome="Ana", ciclo=self.ciclo)

        lista = self.client.get(URL, {"ciclo": self.ciclo.pk})

        self.assertNotContains(lista, "apaga o perseverante e as presenças dele")
        self.assertNotContains(lista, 'aria-describedby="lgpd"')
        self.assertContains(lista, "Excluir a pedido")

    def test_exclusao_a_pedido_apaga_o_registro(self):
        participante = Perseverante.objects.create(nome="Ana Souza", ciclo=self.ciclo)
        url = reverse("cadastros:excluir_perseverante", args=[participante.pk])

        resposta = self.client.post(url, follow=True)

        self.assertRedirects(resposta, f"{URL}?ciclo={self.ciclo.pk}")
        self.assertContains(resposta, "Perseverante excluído a pedido.")
        self.assertNotContains(resposta, "Ana Souza")
        self.assertFalse(Perseverante.objects.filter(pk=participante.pk).exists())

    def test_get_nao_exclui(self):
        participante = Perseverante.objects.create(nome="Ana", ciclo=self.ciclo)
        url = reverse("cadastros:excluir_perseverante", args=[participante.pk])

        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertTrue(Perseverante.objects.filter(pk=participante.pk).exists())

    def test_excluir_inexistente_da_404(self):
        url = reverse("cadastros:excluir_perseverante", args=[999_999])
        self.assertEqual(self.client.post(url).status_code, 404)

    def test_formador_nao_pode_operar_perseverantes(self):
        usuario = Usuario.objects.create_user(
            username="form",
            password="x",
            perfil=Usuario.Perfil.FORMADOR,
        )
        self.client.force_login(usuario)
        participante = Perseverante.objects.create(nome="Ana", ciclo=self.ciclo)

        # Consulta liberada, só leitura: sem cadastro e sem botões de ação.
        consulta = self.client.get(URL, {"ciclo": self.ciclo.pk})
        self.assertContains(consulta, "Ana")
        self.assertNotContains(consulta, "Cadastrar perseverante")
        self.assertNotContains(consulta, "Excluir a pedido")
        self.assertEqual(self.postar().status_code, 403)
        self.assertEqual(
            self.client.get(reverse("cadastros:editar_perseverante", args=[participante.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse("cadastros:inativar_perseverante", args=[participante.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse("cadastros:excluir_perseverante", args=[participante.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse("cadastros:ativar_perseverante", args=[participante.pk])).status_code,
            403,
        )
        self.assertTrue(Perseverante.objects.filter(pk=participante.pk).exists())

    def test_anonimo_e_redirecionado(self):
        self.client.logout()
        participante = Perseverante.objects.create(nome="Ana", ciclo=self.ciclo)
        self.assertEqual(self.client.get(URL).status_code, 302)
        self.assertEqual(self.client.post(URL, {}).status_code, 302)
        self.assertEqual(
            self.client.post(reverse("cadastros:excluir_perseverante", args=[participante.pk])).status_code,
            302,
        )
        self.assertTrue(Perseverante.objects.filter(pk=participante.pk).exists())

"""Ministérios: cadastro, carga inicial, os ministérios de cada formador por turma (0 ou mais) e a aba da tela."""
from io import StringIO
from types import SimpleNamespace

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from cadastros import services as cadastros
from responsabilidades import regras, services
from responsabilidades.models import AtribuicaoMinisterio, Ministerio
from responsabilidades.tests.base import ComTurma
from responsabilidades.tests.test_telas import TelaBase, mensagens


class ComMinisterios(ComTurma):
    def setUp(self):
        super().setUp()
        self.musica = Ministerio.objects.create(nome="Ministério de Música")
        self.intercessao = Ministerio.objects.create(nome="Intercessão")


class CadastroDeMinisterioTests(ComMinisterios, TestCase):
    def test_cadastrar_e_editar(self):
        ministerio = services.cadastrar_ministerio("  Artes ", "Teatro e dança")
        self.assertEqual((ministerio.nome, ministerio.descricao, ministerio.ativo), ("Artes", "Teatro e dança", True))
        ministerio = services.editar_ministerio(ministerio.pk, "Artes cênicas")
        self.assertEqual((services.buscar_ministerio(ministerio.pk).nome, ministerio.descricao), ("Artes cênicas", ""))

    def test_nome_repetido_vira_mensagem_amigavel(self):
        with self.assertRaises(ValidationError) as erro:
            services.cadastrar_ministerio("intercessão")
        self.assertEqual(erro.exception.message_dict, {"nome": ["Já existe um ministério com esse nome."]})

    def test_nome_vazio_e_erro(self):
        with self.assertRaises(ValidationError):
            services.cadastrar_ministerio("  ")

    def test_inativar_e_reativar(self):
        services.inativar_ministerio(self.musica.pk)
        self.assertEqual(services.listar_ministerios(), [self.intercessao])
        self.assertEqual(services.listar_ministerios(incluir_inativos=True), [self.intercessao, self.musica])
        with self.assertRaisesMessage(ValidationError, "já está inativo"):
            services.inativar_ministerio(self.musica.pk)
        services.reativar_ministerio(self.musica.pk)
        with self.assertRaisesMessage(ValidationError, "já está ativo"):
            services.reativar_ministerio(self.musica.pk)

    def test_exclui_sem_atribuicao_e_recusa_com_atribuicao(self):
        AtribuicaoMinisterio.objects.create(formador=self.marina, ministerio=self.musica, ciclo=self.turma)
        with self.assertRaisesMessage(ValidationError, "Use Inativar."):
            services.excluir_ministerio(self.musica.pk)
        services.excluir_ministerio(self.intercessao.pk)
        self.assertEqual(list(Ministerio.objects.all()), [self.musica])

    def test_formador_com_ministerio_nao_e_excluido(self):
        services.definir_ministerios_do_formador(self.joao.pk, self.turma.pk, [self.musica.pk])
        with self.assertRaisesMessage(ValidationError, "ministério"):
            cadastros.excluir_formador(self.joao.pk)


class CarregarMinisteriosTests(TestCase):
    def rodar(self):
        saida = StringIO()
        call_command("carregar_ministerios", stdout=saida)
        return saida.getvalue()

    def test_cria_os_sete_e_nao_duplica(self):
        self.assertIn("7 ministério(s) criado(s)", self.rodar())
        self.assertIn("0 ministério(s) criado(s)", self.rodar())
        self.assertEqual(
            sorted(Ministerio.objects.values_list("nome", flat=True)),
            ["Artes", "Comunicação", "Cura e Libertação", "Intercessão", "Ministério de Música", "Pregação",
             "Promoção Humana"],
        )

    def test_nao_duplica_com_maiusculas_diferentes(self):
        Ministerio.objects.create(nome="ARTES")
        self.rodar()
        self.assertEqual(Ministerio.objects.filter(nome__iexact="artes").count(), 1)


class MinisteriosDoFormadorTests(ComMinisterios, TestCase):
    def test_definir_troca_o_conjunto_inteiro(self):
        services.definir_ministerios_do_formador(self.marina.pk, self.turma.pk, [self.musica.pk])
        ministerios = services.definir_ministerios_do_formador(self.marina.pk, self.turma.pk, [str(self.intercessao.pk)])
        self.assertEqual(ministerios, [self.intercessao])
        self.assertEqual(AtribuicaoMinisterio.objects.count(), 1)

    def test_zero_ministerios_vale(self):
        services.definir_ministerios_do_formador(self.marina.pk, self.turma.pk, [self.musica.pk])
        self.assertEqual(services.definir_ministerios_do_formador(self.marina.pk, self.turma.pk, []), [])

    def test_vale_so_para_a_turma_e_muitos_para_muitos(self):
        services.definir_ministerios_do_formador(self.marina.pk, self.turma.pk, [self.musica.pk, self.intercessao.pk])
        services.definir_ministerios_do_formador(self.joao.pk, self.turma.pk, [self.musica.pk])
        self.assertEqual(services.ministerios_do_formador(self.marina.pk, self.outra_turma.pk), [])
        with self.assertNumQueries(1):
            por_formador = services.ministerios_por_formador(self.turma.pk)
        self.assertEqual(
            por_formador, {self.marina.pk: [self.intercessao, self.musica], self.joao.pk: [self.musica]}
        )

    def test_ministerio_inativo_nao_entra_e_o_antigo_fica_guardado(self):
        services.definir_ministerios_do_formador(self.marina.pk, self.turma.pk, [self.musica.pk])
        services.inativar_ministerio(self.musica.pk)
        with self.assertRaises(ValidationError):
            services.definir_ministerios_do_formador(self.marina.pk, self.turma.pk, [self.musica.pk])
        self.assertEqual(services.ministerios_do_formador(self.marina.pk, self.turma.pk), [])
        services.reativar_ministerio(self.musica.pk)
        self.assertEqual(services.ministerios_do_formador(self.marina.pk, self.turma.pk), [self.musica])

    def test_formador_inativo_nao_recebe_e_turma_encerrada_recusa(self):
        self.joao.ativo = False
        self.joao.save()
        with self.assertRaisesMessage(ValidationError, "inativo"):
            services.definir_ministerios_do_formador(self.joao.pk, self.turma.pk, [self.musica.pk])
        cadastros.encerrar_ciclo(self.turma.pk)
        with self.assertRaisesMessage(ValidationError, "Turma encerrada"):
            services.definir_ministerios_do_formador(self.marina.pk, self.turma.pk, [self.musica.pk])


class MontarMinisteriosTests(SimpleTestCase):
    """Sem banco (NFM001): a contagem por ministério só conta formadores ativos, e nenhum ministério não gera aviso."""

    def test_contagem_e_sem_aviso(self):
        ciclo = SimpleNamespace(situacao="aberto", Situacao=SimpleNamespace(ENCERRADO="encerrado"))
        ana = SimpleNamespace(pk=1, nome="Ana", ativo=True)
        rui = SimpleNamespace(pk=2, nome="Rui", ativo=False)
        artes = SimpleNamespace(pk=10, nome="Artes")
        dados = regras.montar_responsabilidades(
            ciclo, [ana, rui], [], [], {}, {}, ministerios=[artes], ministerios_por_formador={1: [artes], 2: [artes]},
        )
        self.assertEqual(dados["ministerios"], [{"ministerio": artes, "formadores": [ana]}])
        self.assertEqual(dados["formadores"][0]["ministerios"], [artes])
        self.assertFalse([a for a in dados["avisos"] if "ministério" in a.texto])


class AbaMinisteriosTests(ComMinisterios, TelaBase):
    def test_aba_com_formadores_nas_linhas_e_ministerios_nas_colunas(self):
        services.definir_ministerios_do_formador(self.marina.pk, self.turma.pk, [self.musica.pk])
        pagina = self.ver("ministerios").content.decode()
        self.assertIn(">Ministérios</a>", pagina)
        self.assertIn(
            f'form="f-ministerios-{self.marina.pk}" name="ministerio_ids" value="{self.musica.pk}" checked', pagina
        )
        self.assertIn('<details class="gerenciar-frentes">', pagina)
        self.assertIn("Gerenciar ministérios", pagina)
        self.assertIn("Cadastrar ministério", pagina)

    def test_sem_ministerio_ativo_mostra_tela_vazia_com_cadastro(self):
        Ministerio.objects.all().delete()
        self.assertContains(self.ver("ministerios"), "Nenhum ministério ativo")

    def test_salvar_grava_o_conjunto_da_linha(self):
        resposta = self.client.post(
            reverse("responsabilidades:salvar_ministerios", args=[self.marina.pk]),
            {"ciclo": self.turma.pk, "ministerio_ids": [self.musica.pk, self.intercessao.pk]},
            follow=True,
        )
        self.assertEqual(
            services.ministerios_do_formador(self.marina.pk, self.turma.pk), [self.intercessao, self.musica]
        )
        self.assertIn("Ministérios de Marina salvos (2).", mensagens(resposta))

    def test_caixa_salva_sozinha_e_responde_json(self):
        resposta = self.client.post(
            reverse("responsabilidades:salvar_ministerios", args=[self.marina.pk]),
            {"ciclo": self.turma.pk, "ministerio_ids": [self.musica.pk]},
            headers={"X-Autosalvar": "1"},
        )
        self.assertEqual(resposta.json(), {"ok": True, "erro": None})
        self.assertEqual(services.ministerios_do_formador(self.marina.pk, self.turma.pk), [self.musica])

    def test_cadastrar_volta_para_a_aba_e_repetido_reabre_o_dialogo(self):
        url = reverse("responsabilidades:cadastrar_ministerio")
        resposta = self.client.post(url, {"nome": "Artes", "ciclo": self.turma.pk})
        self.assertEqual(resposta.url, f"{self.url}?ciclo={self.turma.pk}&aba=ministerios")
        resposta = self.client.post(
            url, {"nome": "artes", "ciclo": self.turma.pk}, QUERY_STRING=f"ciclo={self.turma.pk}&aba=ministerios"
        )
        self.assertContains(resposta, "data-aberto")
        self.assertEqual(Ministerio.objects.filter(nome__iexact="artes").count(), 1)

    def test_editar_inativar_reativar_e_excluir(self):
        self.client.post(
            reverse("responsabilidades:editar_ministerio", args=[self.musica.pk]),
            {"nome": "Música", "ciclo": self.turma.pk},
        )
        self.musica.refresh_from_db()
        self.assertEqual(self.musica.nome, "Música")
        resposta = self.client.post(
            reverse("responsabilidades:inativar_ministerio", args=[self.musica.pk]), {"ciclo": self.turma.pk}
        )
        self.assertIn("aba=ministerios", resposta.url)
        self.musica.refresh_from_db()
        self.assertFalse(self.musica.ativo)
        self.client.post(reverse("responsabilidades:reativar_ministerio", args=[self.musica.pk]))
        self.musica.refresh_from_db()
        self.assertTrue(self.musica.ativo)
        resposta = self.client.post(reverse("responsabilidades:excluir_ministerio", args=[self.musica.pk]), follow=True)
        self.assertIn("Ministério “Música” excluído.", mensagens(resposta))
        self.assertEqual(
            self.client.post(reverse("responsabilidades:excluir_ministerio", args=[99999])).status_code, 404
        )

    def test_turma_encerrada_e_so_consulta(self):
        services.definir_ministerios_do_formador(self.marina.pk, self.turma.pk, [self.musica.pk])
        cadastros.encerrar_ciclo(self.turma.pk)
        pagina = self.ver("ministerios").content.decode()
        for marca in ('name="ministerio_ids"', "dlg-ministerio", "Cadastrar ministério", "Inativar"):
            self.assertNotIn(marca, pagina)
        self.assertIn("Ministério de Música", pagina)

    def test_formador_nao_grava_ministerios(self):
        self.client.force_login(self.usuario_formador)
        for nome, args in [
            ("salvar_ministerios", [self.marina.pk]),
            ("cadastrar_ministerio", []),
            ("editar_ministerio", [self.musica.pk]),
            ("inativar_ministerio", [self.musica.pk]),
            ("reativar_ministerio", [self.musica.pk]),
            ("excluir_ministerio", [self.musica.pk]),
        ]:
            with self.subTest(nome=nome):
                resposta = self.client.post(reverse(f"responsabilidades:{nome}", args=args), {"nome": "X"})
                self.assertEqual(resposta.status_code, 403)


class EnderecoAntigoTests(TelaBase):
    def test_distribuicao_leva_para_responsabilidades_com_a_consulta(self):
        resposta = self.client.get("/distribuicao/", {"ciclo": self.turma.pk, "aba": "frentes"})
        self.assertRedirects(resposta, f"{self.url}?ciclo={self.turma.pk}&aba=frentes")
        self.assertEqual(self.url, "/responsabilidades/")

    def test_formador_continua_barrado_no_destino(self):
        self.client.force_login(self.usuario_formador)
        resposta = self.client.get("/distribuicao/", follow=True)
        self.assertEqual(resposta.status_code, 403)


class CarregarSeVazioTests(TestCase):
    """--se-vazio (usado no deploy): a carga só acontece na primeira vez, para não recriar o que foi renomeado."""

    def rodar(self, comando):
        saida = StringIO()
        call_command(comando, "--se-vazio", stdout=saida)
        return saida.getvalue()

    def test_tabela_vazia_carrega(self):
        self.assertIn("7 ministério(s) criado(s)", self.rodar("carregar_ministerios"))
        self.assertIn("5 frente(s) criada(s)", self.rodar("carregar_frentes"))

    def test_com_algum_cadastro_nem_inativo_nao_carrega(self):
        Ministerio.objects.create(nome="Música", ativo=False)
        self.assertIn("0 ministério(s) criado(s)", self.rodar("carregar_ministerios"))
        self.assertEqual(list(Ministerio.objects.values_list("nome", flat=True)), ["Música"])

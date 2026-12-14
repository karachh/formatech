"""Frentes: cadastro, ativação, carga inicial e as frentes de cada formador por turma."""
from io import StringIO

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase

from responsabilidades import services
from responsabilidades.models import AtribuicaoFrente, Frente
from responsabilidades.tests.base import ComTurma


class CadastroDeFrenteTests(ComTurma, TestCase):
    def test_cadastrar_e_editar(self):
        frente = services.cadastrar_frente("  Música ", "Ministério de música")
        self.assertEqual((frente.nome, frente.descricao, frente.ativa), ("Música", "Ministério de música", True))
        frente = services.editar_frente(frente.pk, "Louvor")
        self.assertEqual((services.buscar_frente(frente.pk).nome, frente.descricao), ("Louvor", ""))

    def test_nome_repetido_vira_mensagem_amigavel(self):
        with self.assertRaises(ValidationError) as erro:
            services.cadastrar_frente("ruah")
        self.assertEqual(erro.exception.message_dict, {"nome": ["Já existe uma frente com esse nome."]})

    def test_nome_vazio_e_erro(self):
        with self.assertRaises(ValidationError):
            services.cadastrar_frente("  ")

    def test_inativar_e_reativar(self):
        services.inativar_frente(self.ruah.pk)
        self.assertEqual(services.listar_frentes(), [self.servos])
        self.assertEqual(services.listar_frentes(incluir_inativas=True), [self.servos, self.ruah])
        with self.assertRaisesMessage(ValidationError, "já está inativa"):
            services.inativar_frente(self.ruah.pk)
        services.reativar_frente(self.ruah.pk)
        with self.assertRaisesMessage(ValidationError, "já está ativa"):
            services.reativar_frente(self.ruah.pk)


class CarregarFrentesTests(TestCase):
    def rodar(self):
        saida = StringIO()
        call_command("carregar_frentes", stdout=saida)
        return saida.getvalue()

    def test_cria_as_cinco_e_nao_duplica(self):
        self.assertIn("5 frente(s) criada(s)", self.rodar())
        self.assertIn("0 frente(s) criada(s)", self.rodar())
        self.assertEqual(
            sorted(Frente.objects.values_list("nome", flat=True)),
            ["Consagração à Nossa Senhora", "Formação de servos", "Formação integral", "Perseverança", "Ruah"],
        )

    def test_nao_duplica_com_maiusculas_diferentes(self):
        Frente.objects.create(nome="RUAH")
        self.rodar()
        self.assertEqual(Frente.objects.filter(nome__iexact="ruah").count(), 1)


class FrentesDoFormadorTests(ComTurma, TestCase):
    def test_definir_troca_o_conjunto_inteiro(self):
        services.definir_frentes_do_formador(self.marina.pk, self.turma.pk, [self.ruah.pk])
        frentes = services.definir_frentes_do_formador(self.marina.pk, self.turma.pk, [str(self.servos.pk)])
        self.assertEqual(frentes, [self.servos])
        self.assertEqual(services.frentes_do_formador(self.marina.pk, self.turma.pk), [self.servos])
        self.assertEqual(AtribuicaoFrente.objects.count(), 1)

    def test_vale_so_para_a_turma(self):
        services.definir_frentes_do_formador(self.marina.pk, self.turma.pk, [self.ruah.pk])
        self.assertEqual(services.frentes_do_formador(self.marina.pk, self.outra_turma.pk), [])

    def test_muitos_para_muitos(self):
        services.definir_frentes_do_formador(self.marina.pk, self.turma.pk, [self.ruah.pk, self.servos.pk])
        services.definir_frentes_do_formador(self.joao.pk, self.turma.pk, [self.ruah.pk])
        self.assertEqual(services.formadores_da_frente(self.ruah.pk, self.turma.pk), [self.joao, self.marina])
        with self.assertNumQueries(1):
            por_formador = services.frentes_por_formador(self.turma.pk)
        self.assertEqual(por_formador, {self.marina.pk: [self.servos, self.ruah], self.joao.pk: [self.ruah]})

    def test_conjunto_vazio_tira_todas(self):
        services.definir_frentes_do_formador(self.marina.pk, self.turma.pk, [self.ruah.pk])
        self.assertEqual(services.definir_frentes_do_formador(self.marina.pk, self.turma.pk, []), [])

    def test_frente_inativa_nao_entra_e_a_antiga_fica_guardada(self):
        services.definir_frentes_do_formador(self.marina.pk, self.turma.pk, [self.ruah.pk])
        services.inativar_frente(self.ruah.pk)
        with self.assertRaises(ValidationError):
            services.definir_frentes_do_formador(self.marina.pk, self.turma.pk, [self.ruah.pk])
        services.definir_frentes_do_formador(self.marina.pk, self.turma.pk, [self.servos.pk])
        self.assertEqual(services.frentes_do_formador(self.marina.pk, self.turma.pk), [self.servos])
        services.reativar_frente(self.ruah.pk)
        self.assertEqual(services.frentes_do_formador(self.marina.pk, self.turma.pk), [self.servos, self.ruah])

    def test_formador_inativo_nao_recebe_frente(self):
        self.joao.ativo = False
        self.joao.save()
        with self.assertRaisesMessage(ValidationError, "inativo"):
            services.definir_frentes_do_formador(self.joao.pk, self.turma.pk, [self.ruah.pk])

    def test_formador_ou_turma_inexistente(self):
        with self.assertRaises(ValidationError):
            services.definir_frentes_do_formador(999, self.turma.pk, [])
        with self.assertRaises(ValidationError):
            services.definir_frentes_do_formador(self.marina.pk, 999, [])


class ExcluirFrenteTests(ComTurma, TestCase):
    def test_exclui_frente_sem_atribuicao(self):
        services.excluir_frente(self.ruah.pk)
        self.assertFalse(Frente.objects.filter(pk=self.ruah.pk).exists())

    def test_frente_atribuida_nao_e_excluida(self):
        AtribuicaoFrente.objects.create(formador=self.marina, frente=self.ruah, ciclo=self.turma)
        with self.assertRaisesMessage(ValidationError, "Use Inativar."):
            services.excluir_frente(self.ruah.pk)
        self.assertTrue(Frente.objects.filter(pk=self.ruah.pk).exists())

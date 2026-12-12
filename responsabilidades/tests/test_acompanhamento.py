"""Responsável de cada perseverante: atribuir, remover, restaurar (desfazer) e histórico."""
import json
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase

from cadastros import services as cadastros
from cadastros.models import Perseverante
from responsabilidades import services
from responsabilidades.models import Acompanhamento
from responsabilidades.tests.base import HOJE, ComTurma

DEPOIS = HOJE + timedelta(days=10)


class AtribuirTests(ComTurma, TestCase):
    def test_atribuir_abre_acompanhamento(self):
        resultado = services.atribuir_perseverantes(self.marina.pk, [self.ana.pk, str(self.bia.pk)], HOJE)
        self.assertEqual(resultado.atribuidos, [self.ana, self.bia])
        self.assertEqual(resultado.sem_mudanca, [])
        self.assertEqual(resultado.anteriores, {self.ana.pk: None, self.bia.pk: None})
        self.assertEqual(services.responsavel_do_perseverante(self.ana.pk), self.marina)
        self.assertEqual(Acompanhamento.objects.get(perseverante=self.ana).inicio, HOJE)

    def test_mesmo_responsavel_nao_muda_nada(self):
        services.atribuir_perseverantes(self.marina.pk, [self.ana.pk], HOJE)
        resultado = services.atribuir_perseverantes(self.marina.pk, [self.ana.pk], DEPOIS)
        self.assertEqual((resultado.atribuidos, resultado.sem_mudanca, resultado.anteriores), ([], [self.ana], {}))
        self.assertEqual(Acompanhamento.objects.count(), 1)

    def test_trocar_fecha_o_anterior_e_abre_outro(self):  # RN007
        services.atribuir_perseverantes(self.marina.pk, [self.ana.pk], HOJE)
        resultado = services.atribuir_perseverantes(self.joao.pk, [self.ana.pk], DEPOIS)
        self.assertEqual(resultado.anteriores, {self.ana.pk: self.marina.pk})
        antigo, novo = Acompanhamento.objects.order_by("id")
        self.assertEqual((antigo.formador, antigo.inicio, antigo.fim), (self.marina, HOJE, DEPOIS))
        self.assertEqual((novo.formador, novo.inicio, novo.fim), (self.joao, DEPOIS, None))

    def test_perseverante_inativo_e_erro(self):
        cadastros.inativar_perseverante(self.caio.pk)
        with self.assertRaisesMessage(ValidationError, "inativo"):
            services.atribuir_perseverantes(self.marina.pk, [self.ana.pk, self.caio.pk], HOJE)
        self.assertFalse(Acompanhamento.objects.exists())  # NFR001: nada do lote foi gravado

    def test_perseverante_de_outra_turma_e_erro(self):
        de_fora = Perseverante.objects.create(nome="Zé", ciclo=self.outra_turma)
        with self.assertRaisesMessage(ValidationError, "mesma turma"):
            services.atribuir_perseverantes(self.marina.pk, [self.ana.pk, de_fora.pk], HOJE)

    def test_formador_inativo_ou_inexistente_e_erro(self):
        with self.assertRaises(ValidationError):
            services.atribuir_perseverantes(999, [self.ana.pk], HOJE)
        self.joao.ativo = False
        self.joao.save()
        with self.assertRaisesMessage(ValidationError, "inativo"):
            services.atribuir_perseverantes(self.joao.pk, [self.ana.pk], HOJE)

    def test_lista_vazia_ou_perseverante_inexistente_e_erro(self):
        with self.assertRaisesMessage(ValidationError, "ao menos um"):
            services.atribuir_perseverantes(self.marina.pk, [], HOJE)
        with self.assertRaisesMessage(ValidationError, "não encontrado"):
            services.atribuir_perseverantes(self.marina.pk, [999], HOJE)

    def test_data_antes_do_inicio_vira_mensagem(self):
        services.atribuir_perseverantes(self.marina.pk, [self.ana.pk], DEPOIS)
        with self.assertRaisesMessage(ValidationError, "anterior ao início"):
            services.atribuir_perseverantes(self.joao.pk, [self.ana.pk], HOJE)


class RemoverTests(ComTurma, TestCase):
    def test_remover_fecha_o_aberto(self):
        services.atribuir_perseverantes(self.marina.pk, [self.ana.pk], HOJE)
        resultado = services.remover_responsavel([self.ana.pk, self.bia.pk], DEPOIS)
        self.assertEqual((resultado.atribuidos, resultado.sem_mudanca), ([self.ana], [self.bia]))
        self.assertEqual(resultado.anteriores, {self.ana.pk: self.marina.pk})
        self.assertIsNone(services.responsavel_do_perseverante(self.ana.pk))
        self.assertEqual(Acompanhamento.objects.get().fim, DEPOIS)

    def test_remover_de_inativo_e_permitido(self):
        services.atribuir_perseverantes(self.marina.pk, [self.ana.pk], HOJE)
        cadastros.inativar_perseverante(self.ana.pk)
        self.assertEqual(services.remover_responsavel([self.ana.pk], DEPOIS).atribuidos, [self.ana])


class RestaurarTests(ComTurma, TestCase):
    def test_desfaz_uma_atribuicao_em_lote(self):
        services.atribuir_perseverantes(self.marina.pk, [self.ana.pk], HOJE)
        resultado = services.atribuir_perseverantes(self.joao.pk, [self.ana.pk, self.bia.pk], DEPOIS)
        # O desfazer guarda os anteriores em JSON: as chaves voltam como texto.
        anteriores = json.loads(json.dumps(resultado.anteriores))
        desfeito = services.restaurar_responsaveis(anteriores, DEPOIS)
        self.assertEqual(services.responsavel_do_perseverante(self.ana.pk), self.marina)
        self.assertIsNone(services.responsavel_do_perseverante(self.bia.pk))
        self.assertEqual(desfeito.anteriores, {self.ana.pk: self.joao.pk, self.bia.pk: self.joao.pk})

    def test_desfaz_uma_remocao(self):
        services.atribuir_perseverantes(self.marina.pk, [self.ana.pk], HOJE)
        resultado = services.remover_responsavel([self.ana.pk], DEPOIS)
        services.restaurar_responsaveis(resultado.anteriores, DEPOIS)
        self.assertEqual(services.responsavel_do_perseverante(self.ana.pk), self.marina)

    def test_ignora_perseverante_excluido_no_meio_tempo(self):
        resultado = services.atribuir_perseverantes(self.marina.pk, [self.ana.pk, self.bia.pk], HOJE)
        cadastros.excluir_perseverante(self.ana.pk)
        desfeito = services.restaurar_responsaveis(resultado.anteriores, HOJE)
        self.assertEqual(desfeito.atribuidos, [self.bia])
        self.assertIsNone(services.responsavel_do_perseverante(self.bia.pk))

    def test_vazio_ou_todos_excluidos_nao_faz_nada(self):
        self.assertEqual(services.restaurar_responsaveis({}, HOJE).atribuidos, [])
        self.assertEqual(services.restaurar_responsaveis({"999": None}, HOJE).atribuidos, [])


class ConsultasTests(ComTurma, TestCase):
    def test_historico_do_mais_recente_ao_mais_antigo(self):
        services.atribuir_perseverantes(self.marina.pk, [self.ana.pk], HOJE)
        services.atribuir_perseverantes(self.joao.pk, [self.ana.pk], DEPOIS)
        services.remover_responsavel([self.ana.pk], DEPOIS + timedelta(days=5))
        historico = services.historico_do_perseverante(self.ana.pk)
        self.assertEqual(
            [(a.formador, a.inicio, a.fim) for a in historico],
            [(self.joao, DEPOIS, DEPOIS + timedelta(days=5)), (self.marina, HOJE, DEPOIS)],
        )

    def test_responsaveis_e_perseverantes_do_formador(self):
        services.atribuir_perseverantes(self.marina.pk, [self.bia.pk, self.ana.pk], HOJE)
        services.atribuir_perseverantes(self.joao.pk, [self.caio.pk], HOJE)
        cadastros.inativar_perseverante(self.bia.pk)
        with self.assertNumQueries(1):
            responsaveis = services.responsaveis_dos_perseverantes(self.turma.pk)
        self.assertEqual(responsaveis, {self.ana.pk: self.marina, self.bia.pk: self.marina, self.caio.pk: self.joao})
        self.assertEqual(services.perseverantes_do_formador(self.marina.pk, self.turma.pk), [self.ana])
        self.assertEqual(services.perseverantes_do_formador(self.marina.pk, self.outra_turma.pk), [])

    def test_excluir_perseverante_apaga_os_acompanhamentos(self):  # NFC002
        services.atribuir_perseverantes(self.marina.pk, [self.ana.pk], HOJE)
        services.atribuir_perseverantes(self.joao.pk, [self.ana.pk], DEPOIS)
        cadastros.excluir_perseverante(self.ana.pk)
        self.assertFalse(Acompanhamento.objects.filter(perseverante_id=self.ana.pk).exists())
        self.assertEqual(services.historico_do_perseverante(self.ana.pk), [])

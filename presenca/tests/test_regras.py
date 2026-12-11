"""Regras das listas e do resumo da presença: rodam sem banco (NFM001)."""
from django.test import SimpleTestCase

from presenca import services

P, A, J = "presente", "ausente", "justificado"


class FaltasSeguidasTests(SimpleTestCase):
    def test_conta_as_faltas_do_fim_da_lista(self):
        self.assertEqual(services.faltas_seguidas([P, A, A]), 2)
        self.assertEqual(services.faltas_seguidas([A, A, A]), 3)

    def test_presenca_no_fim_zera(self):
        self.assertEqual(services.faltas_seguidas([A, A, P]), 0)

    def test_justificada_interrompe_a_sequencia(self):
        self.assertEqual(services.faltas_seguidas([A, J, A]), 1)
        self.assertEqual(services.faltas_seguidas([A, A, J]), 0)

    def test_faltas_antigas_nao_contam(self):
        self.assertEqual(services.faltas_seguidas([A, A, A, P, A]), 1)

    def test_lista_vazia(self):
        self.assertEqual(services.faltas_seguidas([]), 0)

    def test_com_faltas_seguidas_filtra_pelo_minimo_e_ordena(self):
        linhas = [("Ana", [A, A]), ("Bia", [P, A]), ("Caio", [A, A, A]), ("Davi", [])]
        self.assertEqual(services.com_faltas_seguidas(linhas), [("Caio", 3), ("Ana", 2)])

    def test_minimo_configuravel(self):
        self.assertEqual(services.com_faltas_seguidas([("Bia", [P, A])], minimo=1), [("Bia", 1)])


class FrequenciaBaixaTests(SimpleTestCase):
    def contagem(self, presente=0, ausente=0, justificado=0):
        return {P: presente, A: ausente, J: justificado}

    def test_percentual_sobre_o_que_foi_lancado(self):
        self.assertEqual(services.percentual_de_presenca(self.contagem(3, 1)), 75)
        self.assertEqual(services.percentual_de_presenca(self.contagem(1, 1, 1)), 33)

    def test_sem_nada_lancado_nao_tem_percentual(self):
        self.assertIsNone(services.percentual_de_presenca(self.contagem()))

    def test_abaixo_de_75_entra_e_75_nao(self):
        linhas = [
            ("Ana", self.contagem(3, 1)),        # 75%: fica de fora
            ("Bia", self.contagem(1, 2)),        # 33%
            ("Caio", self.contagem(2, 0, 1)),    # 67%
            ("Davi", self.contagem()),           # nada lançado: fica de fora
        ]
        self.assertEqual(services.abaixo_da_frequencia(linhas), [("Bia", 33), ("Caio", 67)])


class ResumoDaPresencaTests(SimpleTestCase):
    def test_conta_cada_situacao_com_plural(self):
        situacoes = [P] * 18 + [A] * 2 + [J]
        self.assertEqual(services.resumo_da_presenca(situacoes), "18 presentes · 2 ausentes · 1 justificado")

    def test_singular_e_zero(self):
        self.assertEqual(services.resumo_da_presenca([P]), "1 presente · 0 ausentes · 0 justificados")

    def test_aceita_qualquer_iteravel(self):
        self.assertEqual(services.resumo_da_presenca(iter([A, A])), "0 presentes · 2 ausentes · 0 justificados")

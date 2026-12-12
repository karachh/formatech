"""Regras da distribuição sem banco (NFM001): objetos em memória."""
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from cadastros.models import Ciclo, Formador, Perseverante
from responsabilidades import regras
from responsabilidades.models import Frente


class PlanejarMudancasTests(SimpleTestCase):
    def test_mesmo_responsavel_nao_muda_nada(self):
        plano = regras.planejar_mudancas({1: 10}, {1: 10})
        self.assertEqual((plano.mudam, plano.sem_mudanca, plano.fechar, plano.abrir), ([], [1], [], []))
        self.assertEqual(plano.anteriores, {})

    def test_sem_responsavel_so_abre(self):
        plano = regras.planejar_mudancas({}, {1: 10})
        self.assertEqual((plano.fechar, plano.abrir, plano.anteriores), ([], [(1, 10)], {1: None}))

    def test_troca_fecha_o_aberto_e_abre_outro(self):
        plano = regras.planejar_mudancas({1: 10}, {1: 20})
        self.assertEqual((plano.fechar, plano.abrir, plano.anteriores), ([1], [(1, 20)], {1: 10}))

    def test_remover_so_fecha(self):
        plano = regras.planejar_mudancas({1: 10, 2: None}, {1: None, 2: None})
        self.assertEqual((plano.mudam, plano.sem_mudanca), ([1], [2]))
        self.assertEqual((plano.fechar, plano.abrir), ([1], []))

    def test_lote_misturado(self):
        plano = regras.planejar_mudancas({1: 10, 2: 20}, {1: 10, 2: 10, 3: 10})
        self.assertEqual(plano.mudam, [2, 3])
        self.assertEqual(plano.anteriores, {2: 20, 3: None})


class ConferenciasTests(SimpleTestCase):
    def setUp(self):
        self.ana = Perseverante(pk=1, nome="Ana")
        self.bia = Perseverante(pk=2, nome="Bia", ativo=False)

    def test_perseverante_de_outra_turma_e_erro(self):
        with self.assertRaisesMessage(ValidationError, "mesma turma"):
            regras.conferir_perseverantes([1, 3], {1: self.ana, 2: self.bia})

    def test_inativo_e_erro_so_quando_exigido(self):
        with self.assertRaisesMessage(ValidationError, "inativo não recebe responsável: Bia"):
            regras.conferir_perseverantes([1, 2], {1: self.ana, 2: self.bia})
        regras.conferir_perseverantes([1, 2], {1: self.ana, 2: self.bia}, exigir_ativos=False)

    def test_turma_encerrada_recusa(self):
        regras.conferir_turma_aberta(Ciclo(situacao=Ciclo.Situacao.ABERTO))
        with self.assertRaisesMessage(ValidationError, "só consulta"):
            regras.conferir_turma_aberta(Ciclo(situacao=Ciclo.Situacao.ENCERRADO))

    def test_ids_converte_e_tira_repetidos(self):
        self.assertEqual(regras.ids(["3", 1, "3"]), [3, 1])
        with self.assertRaises(ValidationError):
            regras.ids(["x"])

    def test_id_ou_nada(self):
        self.assertEqual([regras.id_ou_nada(v) for v in (None, "", "7", 7)], [None, None, 7, 7])

    def test_planejar_frentes(self):
        self.assertEqual(regras.planejar_frentes([1, 2], [2, 3]), ([3], [1]))
        self.assertEqual(regras.planejar_frentes([1], [1]), ([], []))


class AvisosTests(SimpleTestCase):
    """RN010: avisos, nunca bloqueio. Cada tipo aparece só quando se aplica."""

    def setUp(self):
        self.marina = Formador(pk=1, nome="Marina")
        self.joao = Formador(pk=2, nome="João")
        self.lucas = Formador(pk=3, nome="Lucas", ativo=False)
        self.ana = Perseverante(pk=1, nome="Ana")
        self.bia = Perseverante(pk=2, nome="Bia")
        self.ruah = Frente(pk=1, nome="Ruah")
        self.servos = Frente(pk=2, nome="Servos")

    def avisos(self, frentes_por_formador, responsaveis, formadores=None):
        formadores = formadores or [self.marina, self.joao, self.lucas]
        return regras.avisos_da_distribuicao(
            formadores, [self.ana, self.bia], [self.ruah, self.servos], frentes_por_formador, responsaveis
        )

    def test_tudo_distribuido_nao_avisa(self):
        avisos = self.avisos({1: [self.ruah], 2: [self.servos]}, {1: self.marina, 2: self.joao})
        self.assertEqual(avisos, [])

    def test_cada_tipo_de_aviso(self):
        # Lucas (inativo) tem Servos: não conta como formador da frente.
        avisos = self.avisos({1: [self.ruah], 3: [self.servos]}, {1: self.lucas})
        self.assertEqual(
            [(a.tipo, a.texto, a.alvo) for a in avisos],
            [
                ("perseverante_sem_responsavel", "Bia está sem responsável.", self.bia),
                ("formador_inativo_com_perseverantes", "Lucas está inativo e ainda acompanha 1 perseverante.", self.lucas),
                ("formador_sem_frente", "João não tem frente nesta turma.", self.joao),
                ("frente_sem_formador", "A frente “Servos” não tem formador nesta turma.", self.servos),
            ],
        )

    def test_lista_os_tipos(self):
        self.assertEqual(
            regras.TIPOS_DE_AVISO,
            ["perseverante_sem_responsavel", "formador_inativo_com_perseverantes",
             "formador_sem_frente", "frente_sem_formador"],
        )


class MontarDistribuicaoTests(SimpleTestCase):
    def test_linhas_carga_e_listas(self):
        marina, joao = Formador(pk=1, nome="Marina"), Formador(pk=2, nome="João")
        lucas, rafa = Formador(pk=3, nome="Lucas", ativo=False), Formador(pk=4, nome="Rafa", ativo=False)
        ana, bia, caio = Perseverante(pk=1, nome="Ana"), Perseverante(pk=2, nome="Bia"), Perseverante(pk=3, nome="Caio")
        ruah = Frente(pk=1, nome="Ruah")
        dados = regras.montar_distribuicao(
            Ciclo(situacao=Ciclo.Situacao.ENCERRADO),
            [marina, joao, lucas, rafa], [ana, bia, caio], [ruah], {1: [ruah]}, {1: marina, 2: lucas},
        )
        self.assertFalse(dados["editavel"])
        # Rafa é inativo e não acompanha ninguém: fica fora; Lucas é inativo com perseverante: fica.
        self.assertEqual(
            [(l["formador"], l["perseverantes"], l["carga"], l["frentes"]) for l in dados["formadores"]],
            [(marina, [ana], 1, [ruah]), (joao, [], 0, []), (lucas, [bia], 1, [])],
        )
        self.assertEqual(dados["sem_responsavel"], [caio])
        self.assertEqual(dados["sem_frente"], [joao])
        self.assertEqual(dados["frentes"], [{"frente": ruah, "formadores": [marina]}])
        self.assertEqual(len(dados["avisos"]), 3)

from datetime import date
from types import SimpleNamespace as NS

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from acesso.models import Usuario
from cadastros.models import Ciclo, Formador, Tema
from cronograma import selos
from cronograma.models import Formacao

TEMA = NS(pk=1, nome="Oração", tipo="apostila")


def formador(pk, nome):
    return NS(pk=pk, nome=nome)


def formacao(pk, dia, formador_=None, tema=TEMA, situacao="prevista"):
    return NS(
        pk=pk, data=date(2027, 3, dia), tema=tema, tema_id=tema.pk if tema else None,
        formador=formador_, formador_id=formador_.pk if formador_ else None,
        situacao=situacao, titulo=tema.nome if tema else "Sem tema",
    )


ANA, BIA = formador(1, "Ana"), formador(2, "Bia")


def selos_de(alvo, turma, historicos=None, formadores=(ANA, BIA)):
    return {s.formador.pk: s for s in selos.montar_selos(alvo, list(formadores), turma, historicos or {})}


class SelosPuroTests(SimpleTestCase):
    def test_ja_deu_o_tema_e_a_data_da_ultima_vez(self):
        alvo = formacao(10, 20)
        historico = {1: [formacao(5, 14, ANA), formacao(4, 2, ANA)]}
        r = selos_de(alvo, [alvo], historico)
        self.assertEqual([s.codigo for s in r[1].selos], ["formador_ja_ministrou_tema"])
        self.assertEqual(r[1].selos[0].rotulo, "já deu este tema")
        self.assertEqual(r[1].ultima_vez, date(2027, 3, 14))  # a mais recente

    def test_nunca_deu_o_tema(self):
        alvo = formacao(10, 20)
        r = selos_de(alvo, [alvo], {2: [formacao(5, 14, BIA, tema=NS(pk=9, nome="Outro", tipo="apostila"))]})
        self.assertEqual(r[2].selos, [])
        self.assertIsNone(r[2].ultima_vez)
        self.assertTrue(r[2].tem_tema)

    def test_formacao_sem_tema_nao_tem_ultima_vez(self):
        alvo = formacao(10, 20, tema=None)
        r = selos_de(alvo, [alvo], {1: [formacao(5, 14, ANA)]})
        self.assertFalse(r[1].tem_tema)
        self.assertIsNone(r[1].ultima_vez)
        self.assertEqual(r[1].selos, [])

    def test_duas_formacoes_seguidas_com_a_anterior(self):
        anterior = formacao(9, 13, ANA, tema=NS(pk=2, nome="Fé", tipo="apostila"))
        alvo = formacao(10, 20)
        r = selos_de(alvo, [anterior, alvo])
        self.assertEqual([s.codigo for s in r[1].selos], ["formador_seguido"])
        self.assertEqual(r[2].selos, [])

    def test_duas_formacoes_seguidas_com_a_proxima(self):
        alvo = formacao(10, 13)
        proxima = formacao(11, 20, ANA, tema=NS(pk=2, nome="Fé", tipo="apostila"))
        r = selos_de(alvo, [alvo, proxima])
        self.assertEqual([s.codigo for s in r[1].selos], ["formador_seguido"])

    def test_par_que_ja_existia_na_turma_nao_vira_selo(self):
        a = formacao(8, 6, ANA, tema=NS(pk=3, nome="A", tipo="apostila"))
        b = formacao(9, 13, ANA, tema=NS(pk=2, nome="B", tipo="apostila"))
        alvo = formacao(10, 20)
        r = selos_de(alvo, [a, b, alvo])
        self.assertEqual([s.codigo for s in r[1].selos], ["formador_seguido"])  # b → alvo é novo
        r2 = selos_de(formacao(10, 27), [a, b, formacao(11, 20, BIA), formacao(10, 27)])
        self.assertEqual(r2[1].selos, [])  # Bia entre os dois: Ana não fica seguida

    def test_cancelada_nao_conta_como_seguida_nem_na_carga(self):
        cancelada = formacao(9, 13, ANA, situacao="cancelada", tema=NS(pk=2, nome="Fé", tipo="apostila"))
        alvo = formacao(10, 20)
        r = selos_de(alvo, [cancelada, alvo])
        self.assertEqual(r[1].selos, [])
        self.assertEqual(r[1].carga, 0)

    def test_carga_conta_so_a_turma_recebida(self):
        turma = [formacao(1, 6, ANA, tema=NS(pk=3, nome="A", tipo="apostila")), formacao(2, 13, ANA, tema=NS(pk=4, nome="B", tipo="apostila")), formacao(10, 27)]
        r = selos_de(turma[-1], turma)
        self.assertEqual((r[1].carga, r[2].carga), (2, 0))

    def test_os_dois_selos_juntos_e_ninguem_e_bloqueado(self):
        anterior = formacao(9, 13, ANA, tema=NS(pk=2, nome="Fé", tipo="apostila"))
        alvo = formacao(10, 20)
        r = selos_de(alvo, [anterior, alvo], {1: [formacao(5, 14, ANA)]})
        self.assertEqual({s.codigo for s in r[1].selos}, {"formador_ja_ministrou_tema", "formador_seguido"})
        self.assertEqual(len(r), 2)  # todos continuam na lista

    def test_nao_altera_a_formacao_recebida(self):
        alvo = formacao(10, 20)
        selos_de(alvo, [alvo])
        self.assertIsNone(alvo.formador)


class SeletorTelaTests(TestCase):
    def setUp(self):
        Ciclo.objects.create(nome="2027", inicio=date(2027, 1, 1), fim=date(2027, 12, 31))
        mk = lambda n: Formador.objects.create(nome=n, inicio_servico=date(2020, 1, 1), ff1=True)
        self.ana, self.bia = mk("Ana"), mk("Bia")
        self.tema = Tema.objects.create(nome="Oração", tipo="apostila", rotulo="1")
        Formacao.objects.create(data=date(2027, 2, 14), tema=self.tema, formador=self.ana, situacao="realizada")
        self.alvo = Formacao.objects.create(data=date(2027, 3, 20), tema=self.tema)
        c = Usuario.objects.create_user(username="c", password="x", perfil=Usuario.Perfil.COORDENADOR)
        self.client.force_login(c)

    def test_escalar_mostra_selo_e_ultima_vez_antes_de_escolher(self):
        r = self.client.get(reverse("cronograma:escalar_formador", args=[self.alvo.pk]))
        self.assertContains(r, "já deu este tema")
        self.assertContains(r, "deu este tema em 14/02")
        self.assertContains(r, "nunca deu este tema")
        self.assertContains(r, f'value="{self.ana.pk}"')  # continua escolhível

    def test_escalar_com_selo_ainda_grava(self):
        r = self.client.post(reverse("cronograma:escalar_formador", args=[self.alvo.pk]), {"formador_id": self.ana.pk})
        self.assertEqual(r.status_code, 302)
        self.alvo.refresh_from_db()
        self.assertEqual(self.alvo.formador, self.ana)

    def test_trocar_lista_os_outros_com_selos(self):
        self.alvo.formador = self.bia
        self.alvo.save()
        r = self.client.get(reverse("cronograma:trocar_formador", args=[self.alvo.pk]))
        self.assertContains(r, "já deu este tema")
        self.assertNotContains(r, f'name="formador_id" value="{self.bia.pk}"')

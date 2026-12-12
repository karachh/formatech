from datetime import date, timedelta
from io import BytesIO
from types import SimpleNamespace

from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from acesso.models import Usuario
from cadastros.models import Ciclo, Formador, Perseverante
from cronograma.models import Formacao
from presenca.models import Presenca
from relatorios import services
from responsabilidades import services as responsabilidades

LISTAS = reverse("relatorios:listas")


def pessoa(pk, nome="x"):
    return SimpleNamespace(pk=pk, nome=nome)


class RegrasPurasTests(SimpleTestCase):
    """As regras novas recebem listas simples e rodam sem banco (NFM001)."""

    def test_pendencias_escondem_o_que_esta_zerado(self):
        todas = services.pendencias_da_distribuicao([pessoa(1)], [pessoa(2), pessoa(3)])
        self.assertEqual([(p["chave"], p["total"], p["aba"]) for p in todas],
                         [("sem-responsavel", 1, "perseverantes"), ("sem-frente", 2, "frentes")])
        so_frente = services.pendencias_da_distribuicao([], [pessoa(2)])
        self.assertEqual([p["chave"] for p in so_frente], ["sem-frente"])
        self.assertEqual(services.pendencias_da_distribuicao([], []), [])

    def test_sem_responsavel(self):
        bia, davi = pessoa(1, "Bia"), pessoa(2, "Davi")
        self.assertEqual(services.perseverantes_sem_responsavel([bia, davi], {1: pessoa(9)}), [davi])
        self.assertEqual(services.perseverantes_sem_responsavel([], {}), [])

    def test_com_responsavel_e_filtro_so_os_meus(self):
        ana, beto = pessoa(10, "Ana"), pessoa(11, "Beto")
        bia, davi, eva = pessoa(1), pessoa(2), pessoa(3)
        itens = services.com_responsavel([(bia, 2), (davi, 3), (eva, 4)], {1: ana, 2: beto})
        self.assertEqual(itens, [(bia, 2, ana), (davi, 3, beto), (eva, 4, None)])
        self.assertEqual(services.do_formador(itens, 10), [(bia, 2, ana)])
        self.assertEqual(services.do_formador(itens, 99), [])

    def test_meus_perseverantes_por_nome_com_faltas_so_a_partir_do_minimo(self):
        bia, ana = pessoa(1, "bia"), pessoa(2, "Ana")
        linhas = [(bia, {"presente": 1, "ausente": 1, "justificado": 0}), (ana, {"presente": 0, "ausente": 0, "justificado": 0})]
        resultado = services.montar_meus_perseverantes(linhas, {1: 2})
        self.assertEqual(resultado, [
            {"perseverante": ana, "percentual": None, "faltas": None},
            {"perseverante": bia, "percentual": 50, "faltas": 2},
        ])
        self.assertEqual(services.montar_meus_perseverantes([], {}), [])

    def test_linhas_de_responsaveis_inclui_quem_nao_tem(self):
        distribuicao = {
            "formadores": [{"formador": pessoa(10, "Ana"), "perseverantes": [pessoa(2, "davi"), pessoa(1, "Bia")]}],
            "sem_responsavel": [pessoa(3, "Caio")],
        }
        self.assertEqual(
            services.linhas_de_responsaveis(distribuicao),
            [("Bia", "Ana"), ("Caio", "Sem responsável"), ("davi", "Ana")],
        )


class Base(TestCase):
    def setUp(self):
        self.hoje = timezone.localdate()
        self.ciclo = Ciclo.objects.create(nome="Atual", inicio=self.hoje - timedelta(days=60), fim=self.hoje + timedelta(days=60))
        self.ana = Formador.objects.create(nome="Ana", inicio_servico=date(2020, 1, 1))
        self.beto = Formador.objects.create(nome="Beto", inicio_servico=date(2020, 1, 1))
        self.usuario_ana = Usuario.objects.create_user(username="ana", password="x", perfil=Usuario.Perfil.FORMADOR)
        self.usuario_beto = Usuario.objects.create_user(username="beto", password="x", perfil=Usuario.Perfil.FORMADOR)
        self.coordenador = Usuario.objects.create_user(username="c", password="x", perfil=Usuario.Perfil.COORDENADOR)
        Formador.objects.filter(pk=self.ana.pk).update(usuario=self.usuario_ana)
        Formador.objects.filter(pk=self.beto.pk).update(usuario=self.usuario_beto)
        self.bia = Perseverante.objects.create(nome="Bia", ciclo=self.ciclo)
        self.davi = Perseverante.objects.create(nome="Davi", ciclo=self.ciclo)
        self.eva = Perseverante.objects.create(nome="Eva", ciclo=self.ciclo)
        self.realizadas = [
            Formacao.objects.create(
                data=self.hoje - timedelta(days=7 * n), formador=self.ana,
                situacao=Formacao.Situacao.REALIZADA, descricao=f"F{n}",
            )
            for n in (3, 2, 1)
        ]
        # Bia e Davi faltaram nas duas últimas; Eva sempre presente.
        for formacao, (bia, davi) in zip(self.realizadas, [("presente", "presente"), ("ausente", "ausente"), ("ausente", "ausente")]):
            Presenca.objects.create(formacao=formacao, perseverante=self.bia, situacao=bia)
            Presenca.objects.create(formacao=formacao, perseverante=self.davi, situacao=davi)
            Presenca.objects.create(formacao=formacao, perseverante=self.eva, situacao="presente")

    def distribuir(self):
        responsabilidades.atribuir_perseverantes(self.ana.pk, [self.bia.pk], self.hoje)
        responsabilidades.atribuir_perseverantes(self.beto.pk, [self.davi.pk], self.hoje)


class InicioDoCoordenadorTests(Base):
    def test_mostra_so_o_que_tem_contagem(self):
        responsabilidades.definir_frentes_do_formador(
            self.ana.pk, self.ciclo.pk, [responsabilidades.cadastrar_frente("Ruah").pk]
        )
        painel = services.painel_do_coordenador(self.hoje)
        self.assertEqual([(p["chave"], p["total"]) for p in painel["distribuicao_pendente"]],
                         [("sem-responsavel", 3), ("sem-frente", 1)])

        self.client.force_login(self.coordenador)
        resposta = self.client.get(reverse("acesso:home"))
        self.assertContains(resposta, "perseverantes sem responsável")
        self.assertContains(resposta, "formadores sem frente")

    def test_item_zerado_nao_aparece(self):
        responsabilidades.atribuir_perseverantes(self.ana.pk, [self.bia.pk, self.davi.pk, self.eva.pk], self.hoje)
        self.client.force_login(self.coordenador)
        resposta = self.client.get(reverse("acesso:home"))
        self.assertNotContains(resposta, "perseverantes sem responsável")
        self.assertContains(resposta, "formadores sem frente")

    def test_lista_sem_responsavel_nao_repete_na_atencao(self):
        chaves = [lista["chave"] for lista in services.painel_do_coordenador(self.hoje)["listas_com_itens"]]
        self.assertNotIn(services.LISTA_SEM_RESPONSAVEL, chaves)


class InicioDoFormadorTests(Base):
    def test_frentes_e_perseverantes_do_formador(self):
        self.distribuir()
        ruah = responsabilidades.cadastrar_frente("Ruah")
        responsabilidades.definir_frentes_do_formador(self.ana.pk, self.ciclo.pk, [ruah.pk])
        self.client.force_login(self.usuario_ana)
        resposta = self.client.get(reverse("acesso:home"))
        self.assertContains(resposta, "Minhas frentes")
        self.assertContains(resposta, "Ruah")
        self.assertContains(resposta, "Meus perseverantes")
        [linha] = resposta.context["painel"]["meus_perseverantes"]
        self.assertEqual((linha["perseverante"], linha["percentual"], linha["faltas"]), (self.bia, 33, 2))
        self.assertNotContains(resposta, "Davi")

    def test_sem_atribuicao_mostra_mensagem_curta(self):
        self.client.force_login(self.usuario_beto)
        resposta = self.client.get(reverse("acesso:home"))
        self.assertContains(resposta, "Você ainda não tem frente nesta turma")
        self.assertContains(resposta, "Você ainda não acompanha perseverantes")

    def test_login_sem_vinculo(self):
        livre = Usuario.objects.create_user(username="livre", password="x", perfil=Usuario.Perfil.FORMADOR)
        self.client.force_login(livre)
        resposta = self.client.get(reverse("acesso:home"))
        self.assertContains(resposta, "Seu login ainda não tem vínculo")
        self.assertNotContains(resposta, "Meus perseverantes")


class ListasComResponsavelTests(Base):
    def chaves(self, resposta):
        return [lista["chave"] for lista in resposta.context["listas"]]

    def test_lista_sem_responsavel_e_coluna_responsavel(self):
        self.distribuir()
        self.client.force_login(self.coordenador)
        resposta = self.client.get(LISTAS, {"ciclo": self.ciclo.pk})
        listas = {lista["chave"]: lista["itens"] for lista in resposta.context["listas"]}
        self.assertEqual(listas[services.LISTA_SEM_RESPONSAVEL], [self.eva])
        self.assertEqual(listas[services.LISTA_FALTAS_SEGUIDAS],
                         [(self.bia, 2, self.ana), (self.davi, 2, self.beto)])
        self.assertContains(resposta, "Perseverantes sem responsável")
        self.assertContains(resposta, "Responsável")

    def test_coordenador_ve_todas_as_listas(self):
        self.client.force_login(self.coordenador)
        resposta = self.client.get(LISTAS, {"ciclo": self.ciclo.pk})
        self.assertEqual(len(self.chaves(resposta)), 5)
        self.assertContains(resposta, reverse("cadastros:editar_perseverante", args=[self.bia.pk]))

    def test_formador_ve_so_listas_de_perseverantes_e_so_os_meus_por_padrao(self):
        self.distribuir()
        self.client.force_login(self.usuario_ana)
        resposta = self.client.get(LISTAS, {"ciclo": self.ciclo.pk})
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(self.chaves(resposta), list(services.LISTAS_DO_FORMADOR))
        faltas = resposta.context["listas"][0]["itens"]
        self.assertEqual(faltas, [(self.bia, 2, self.ana)])
        self.assertContains(resposta, "Ver todos")
        # A edição do perseverante é só do coordenador: o formador não recebe o link.
        self.assertNotContains(resposta, reverse("cadastros:editar_perseverante", args=[self.bia.pk]))

    def test_formador_ve_todos_com_meus_0(self):
        self.distribuir()
        self.client.force_login(self.usuario_ana)
        resposta = self.client.get(LISTAS, {"ciclo": self.ciclo.pk, "meus": "0"})
        self.assertEqual(len(resposta.context["listas"][0]["itens"]), 2)
        self.assertContains(resposta, "Só os meus")

    def test_formador_sem_perseverantes_na_lista_ve_mensagem(self):
        self.distribuir()
        self.client.force_login(self.usuario_beto)
        Presenca.objects.filter(perseverante=self.davi).update(situacao="presente")
        resposta = self.client.get(LISTAS, {"ciclo": self.ciclo.pk})
        self.assertContains(resposta, "Nenhum perseverante seu nesta lista")

    def test_formador_sem_vinculo_nao_tem_filtro(self):
        livre = Usuario.objects.create_user(username="livre", password="x", perfil=Usuario.Perfil.FORMADOR)
        self.client.force_login(livre)
        resposta = self.client.get(LISTAS, {"ciclo": self.ciclo.pk})
        self.assertFalse(resposta.context["so_meus"])
        self.assertNotContains(resposta, "Só os meus")

    def test_formador_nao_ve_listas_do_coordenador_na_tela(self):
        self.client.force_login(self.usuario_ana)
        resposta = self.client.get(LISTAS, {"ciclo": self.ciclo.pk})
        self.assertNotContains(resposta, "Formações sem presença")
        self.assertNotContains(resposta, "Formadores sem formação")

    def test_nada_e_guardado(self):
        self.distribuir()
        from responsabilidades.models import Acompanhamento
        antes = Acompanhamento.objects.count()
        services.listas_da_turma(self.ciclo)
        self.assertEqual(Acompanhamento.objects.count(), antes)


class FechamentoComDistribuicaoTests(Base):
    def setUp(self):
        super().setUp()
        self.distribuir()
        ruah = responsabilidades.cadastrar_frente("Ruah")
        responsabilidades.cadastrar_frente("Perseverança")
        responsabilidades.definir_frentes_do_formador(self.ana.pk, self.ciclo.pk, [ruah.pk])
        Ciclo.objects.filter(pk=self.ciclo.pk).update(situacao=Ciclo.Situacao.ENCERRADO)
        self.client.force_login(self.coordenador)

    def test_tela_mostra_a_distribuicao(self):
        resposta = self.client.get(reverse("relatorios:fechamento"), {"ciclo": self.ciclo.pk})
        self.assertContains(resposta, "Distribuição da turma")
        self.assertContains(resposta, "Nenhum formador")  # frente sem formador
        self.assertEqual(
            resposta.context["relatorio"]["responsaveis"],
            [("Bia", "Ana"), ("Davi", "Beto"), ("Eva", "Sem responsável")],
        )

    def test_excel_tem_a_secao_com_frentes_e_responsaveis(self):
        resposta = self.client.get(reverse("relatorios:excel"), {"ciclo": self.ciclo.pk})
        valores = {c.value for linha in load_workbook(BytesIO(resposta.content)).active.iter_rows() for c in linha}
        for texto in ("Distribuição da turma: frentes", "Distribuição da turma: perseverantes", "Ruah", "Sem responsável"):
            self.assertIn(texto, valores)

    def test_pdf_continua_valido(self):
        resposta = self.client.get(reverse("relatorios:pdf"), {"ciclo": self.ciclo.pk})
        self.assertEqual(resposta.status_code, 200)
        self.assertTrue(resposta.content.startswith(b"%PDF-"))

    def test_turma_sem_distribuicao_mostra_mensagens(self):
        from responsabilidades.models import Acompanhamento, AtribuicaoFrente, Frente
        Acompanhamento.objects.all().delete()
        AtribuicaoFrente.objects.all().delete()
        Frente.objects.all().delete()
        Perseverante.objects.update(ativo=False)
        resposta = self.client.get(reverse("relatorios:fechamento"), {"ciclo": self.ciclo.pk})
        self.assertContains(resposta, "Nenhuma frente cadastrada")
        self.assertContains(resposta, "Nenhum perseverante ativo nesta turma")

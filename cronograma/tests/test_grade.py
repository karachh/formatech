"""Visão Grade do cronograma e arrastar formador para uma data (T6)."""
from datetime import date
from types import SimpleNamespace

from django.contrib.messages import get_messages
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from acesso.models import Usuario
from cadastros.models import Ciclo, Formador, Tema
from cronograma import grade
from cronograma.models import Formacao, TrocaFormador

URL = reverse("cronograma:cronograma")
URL_SOLTAR = reverse("cronograma:soltar_formador")


# ---------- Matriz: regra pura, sem banco (NFM001) ----------

def _formador(pk, nome="F"):
    return SimpleNamespace(pk=pk, nome=nome)


def _formacao(pk, dia, formador=None, situacao="prevista"):
    return SimpleNamespace(
        pk=pk, data=date(2027, 3, dia), formador_id=formador.pk if formador else None, situacao=situacao,
    )


class MatrizDaGradeTests(SimpleTestCase):
    def setUp(self):
        self.ana, self.bia = _formador(1, "Ana"), _formador(2, "Bia")

    def test_celula_propria_so_na_linha_do_formador(self):
        f = _formacao(10, 5, self.ana)
        resultado = grade.montar_grade([f], [self.ana, self.bia])
        ana, bia = resultado["linhas"]
        self.assertTrue(ana["celulas"][0]["propria"])
        self.assertFalse(bia["celulas"][0]["propria"])

    def test_carga_e_ultima_data(self):
        formacoes = [_formacao(1, 5, self.ana), _formacao(2, 19, self.ana), _formacao(3, 12, self.bia)]
        ana, bia = grade.montar_grade(formacoes, [self.ana, self.bia])["linhas"]
        self.assertEqual((ana["carga"], ana["ultima"]), (2, date(2027, 3, 19)))
        self.assertEqual((bia["carga"], bia["ultima"]), (1, date(2027, 3, 12)))

    def test_formador_sem_formacao_tem_carga_zero_e_sem_ultima(self):
        linha = grade.montar_grade([_formacao(1, 5, self.ana)], [self.bia])["linhas"][0]
        self.assertEqual((linha["carga"], linha["ultima"]), (0, None))

    def test_coluna_sem_formador_e_buraco(self):
        resultado = grade.montar_grade([_formacao(1, 5, self.ana), _formacao(2, 12)], [self.ana])
        self.assertEqual([c["buraco"] for c in resultado["colunas"]], [False, True])
        self.assertEqual(resultado["buracos"], 1)

    def test_cancelada_nao_e_coluna_nem_carga(self):
        formacoes = [_formacao(1, 5, self.ana), _formacao(2, 12, self.ana, "cancelada")]
        resultado = grade.montar_grade(formacoes, [self.ana])
        self.assertEqual(len(resultado["colunas"]), 1)
        self.assertEqual(resultado["linhas"][0]["carga"], 1)

    def test_colunas_em_ordem_de_data_e_duas_no_mesmo_dia(self):
        formacoes = [_formacao(3, 12), _formacao(1, 5), _formacao(2, 5)]
        pks = [c["formacao"].pk for c in grade.montar_grade(formacoes, [self.ana])["colunas"]]
        self.assertEqual(pks, [1, 2, 3])

    def test_avisos_so_na_celula_do_formador(self):
        f = _formacao(1, 5, self.ana)
        ana, bia = grade.montar_grade([f], [self.ana, self.bia], {1: ["aviso"]})["linhas"]
        self.assertEqual(ana["celulas"][0]["avisos"], ["aviso"])
        self.assertEqual(bia["celulas"][0]["avisos"], [])

    def test_caso_vazio(self):
        self.assertEqual(grade.montar_grade([], []), {"colunas": [], "linhas": [], "buracos": 0})
        self.assertEqual(grade.montar_grade([], [self.ana])["linhas"][0]["celulas"], [])


# ---------- Telas e arrastar ----------

class GradeBase(TestCase):
    def setUp(self):
        self.ciclo = Ciclo.objects.create(nome="2027", inicio=date(2027, 1, 1), fim=date(2027, 12, 31))
        mk = lambda n: Formador.objects.create(nome=n, inicio_servico=date(2020, 1, 1), ff1=True)
        self.ana, self.bia = mk("Ana"), mk("Bia")
        self.tema = Tema.objects.create(nome="Oração", tipo="apostila", rotulo="1")
        self.vaga = Formacao.objects.create(data=date(2027, 3, 10), tema=self.tema)
        self.da_ana = Formacao.objects.create(data=date(2027, 3, 17), formador=self.ana)
        self.coord = Usuario.objects.create_user(username="coord", password="x", perfil=Usuario.Perfil.COORDENADOR)
        self.client.force_login(self.coord)

    def avisos(self, resposta):
        return [str(m) for m in get_messages(resposta.wsgi_request)]


class VisaoGradeTests(GradeBase):
    def test_grade_mostra_formadores_datas_e_carga(self):
        resposta = self.client.get(URL, {"visao": "grade", "ciclo": self.ciclo.pk})
        self.assertContains(resposta, "tabela-grade")
        self.assertContains(resposta, "10/03")
        self.assertContains(resposta, "sem formador")
        self.assertContains(resposta, "17/03/2027")  # última formação da Ana

    def test_troca_de_visao_preserva_o_ciclo(self):
        resposta = self.client.get(URL, {"visao": "grade", "ciclo": self.ciclo.pk})
        links = {v["chave"]: v["url"] for v in resposta.context["visoes"]}
        self.assertEqual(set(links), {"lista", "calendario", "grade"})
        for url in links.values():
            self.assertIn(f"ciclo={self.ciclo.pk}", url)

    def test_selo_de_aviso_na_celula(self):
        Formacao.objects.create(data=date(2027, 2, 3), tema=self.tema, formador=self.bia, situacao="realizada")
        Formacao.objects.create(data=date(2027, 4, 7), tema=self.tema, formador=self.bia)
        resposta = self.client.get(URL, {"visao": "grade", "ciclo": self.ciclo.pk})
        self.assertContains(resposta, "grade-selo")
        self.assertContains(resposta, "já ministrou")

    def test_links_escalar_e_trocar_por_celula(self):
        resposta = self.client.get(URL, {"visao": "grade", "ciclo": self.ciclo.pk})
        self.assertContains(resposta, f"{reverse('cronograma:escalar_formador', args=[self.vaga.pk])}?formador_id={self.bia.pk}")
        self.assertContains(resposta, reverse("cronograma:trocar_formador", args=[self.da_ana.pk]))

    def test_lista_por_formador_oferece_escalar_nas_datas_sem_formador(self):
        resposta = self.client.get(URL, {"visao": "grade", "ciclo": self.ciclo.pk})
        self.assertContains(resposta, "grade-lista")
        self.assertContains(resposta, f'href="{reverse("cronograma:escalar_formador", args=[self.vaga.pk])}">Escalar')

    def test_turma_sem_formacoes(self):
        Formacao.objects.all().delete()
        resposta = self.client.get(URL, {"visao": "grade", "ciclo": self.ciclo.pk})
        self.assertContains(resposta, "Nenhuma formação nesta turma")
        self.assertNotContains(resposta, "tabela-grade")

    def test_sem_formadores_ativos(self):
        Formador.objects.update(ativo=False)
        resposta = self.client.get(URL, {"visao": "grade", "ciclo": self.ciclo.pk})
        self.assertContains(resposta, "Nenhum formador ativo")
        self.assertNotContains(resposta, "tabela-grade")

    def test_coordenador_ve_painel_arrastavel(self):
        resposta = self.client.get(URL, {"visao": "grade", "ciclo": self.ciclo.pk})
        self.assertContains(resposta, "data-arrastar-form")
        self.assertContains(resposta, f'data-arrastavel data-id="{self.ana.pk}"')
        self.assertContains(resposta, f'data-destino="{self.vaga.pk}"')


class SoltarFormadorTests(GradeBase):
    def soltar(self, formador, formacao, **extra):
        return self.client.post(
            URL_SOLTAR, {"ids": formador.pk, "destino": formacao.pk, "next": URL, **extra}, follow=True
        )

    def test_soltar_em_data_sem_formador_escala(self):
        resposta = self.soltar(self.bia, self.vaga)
        self.vaga.refresh_from_db()
        self.assertEqual(self.vaga.formador, self.bia)
        self.assertEqual(TrocaFormador.objects.count(), 0)
        self.assertIn("escalado", " ".join(self.avisos(resposta)))

    def test_soltar_em_data_com_formador_troca_e_registra(self):
        self.soltar(self.bia, self.da_ana)
        self.da_ana.refresh_from_db()
        self.assertEqual(self.da_ana.formador, self.bia)
        troca = TrocaFormador.objects.get()  # RN007
        self.assertEqual((troca.formador_anterior, troca.formador_novo), (self.ana, self.bia))

    def desfazer(self, resposta):
        token = resposta.wsgi_request.session["desfazer"][-1]["token"]
        return self.client.post(reverse("cronograma:desfazer"), {"token": token, "next": URL}, follow=True)

    def test_desfazer_da_escalacao_volta_a_vaga(self):
        self.desfazer(self.soltar(self.bia, self.vaga))
        self.vaga.refresh_from_db()
        self.assertIsNone(self.vaga.formador)

    def test_desfazer_da_troca_registra_nova_troca(self):
        self.desfazer(self.soltar(self.bia, self.da_ana))
        self.da_ana.refresh_from_db()
        self.assertEqual(self.da_ana.formador, self.ana)
        self.assertEqual(TrocaFormador.objects.count(), 2)  # RN007

    def test_aviso_aparece_depois_e_nao_bloqueia(self):  # RN001
        Formacao.objects.create(data=date(2027, 2, 3), tema=self.tema, formador=self.bia, situacao="realizada")
        resposta = self.soltar(self.bia, self.vaga)
        self.vaga.refresh_from_db()
        self.assertEqual(self.vaga.formador, self.bia)
        self.assertIn("já ministrou", " ".join(self.avisos(resposta)))

    def test_mesmo_formador_vira_mensagem_sem_gravar(self):
        resposta = self.soltar(self.ana, self.da_ana)
        self.assertEqual(TrocaFormador.objects.count(), 0)
        self.assertIn("mesmo", " ".join(self.avisos(resposta)))

    def test_formador_inativo_e_recusado(self):
        Formador.objects.filter(pk=self.bia.pk).update(ativo=False)
        self.soltar(self.bia, self.vaga)
        self.vaga.refresh_from_db()
        self.assertIsNone(self.vaga.formador)

    def test_sem_formador_no_post_so_avisa(self):
        resposta = self.client.post(URL_SOLTAR, {"destino": self.vaga.pk, "next": URL}, follow=True)
        self.assertIn("Solte um formador", " ".join(self.avisos(resposta)))
        self.vaga.refresh_from_db()
        self.assertIsNone(self.vaga.formador)

    def test_destino_invalido_nao_quebra(self):
        resposta = self.client.post(URL_SOLTAR, {"ids": self.bia.pk, "destino": "x", "next": URL}, follow=True)
        self.assertEqual(resposta.status_code, 200)
        resposta = self.client.post(URL_SOLTAR, {"ids": self.bia.pk, "destino": "99999", "next": URL}, follow=True)
        self.assertIn("não encontrada", " ".join(self.avisos(resposta)))

    def test_next_de_outro_site_e_ignorado(self):
        resposta = self.client.post(
            URL_SOLTAR, {"ids": self.bia.pk, "destino": self.vaga.pk, "next": "https://outro.site/"}
        )
        self.assertEqual(resposta.url, URL)

    def test_get_nao_e_aceito(self):
        self.assertEqual(self.client.get(URL_SOLTAR).status_code, 405)


class PermissaoDoFormadorTests(GradeBase):
    def setUp(self):
        super().setUp()
        usuario = Usuario.objects.create_user(username="f", password="x", perfil=Usuario.Perfil.FORMADOR)
        self.ana.usuario = usuario
        self.ana.save()
        self.client.force_login(usuario)

    def test_formador_nao_solta(self):
        resposta = self.client.post(URL_SOLTAR, {"ids": self.bia.pk, "destino": self.vaga.pk})
        self.assertEqual(resposta.status_code, 403)
        self.vaga.refresh_from_db()
        self.assertIsNone(self.vaga.formador)

    def test_formador_nao_abre_o_cronograma_do_coordenador(self):
        self.assertEqual(self.client.get(URL, {"visao": "grade"}).status_code, 403)

    def test_formador_ve_a_grade_so_para_consulta(self):
        resposta = self.client.get(reverse("cronograma:meu_cronograma"), {"visao": "grade", "ciclo": self.ciclo.pk})
        self.assertContains(resposta, "tabela-grade")
        self.assertNotContains(resposta, "data-arrastar")
        self.assertNotContains(resposta, "data-solta")
        self.assertNotContains(resposta, "grade-acao")
        self.assertNotContains(resposta, "Escalar")

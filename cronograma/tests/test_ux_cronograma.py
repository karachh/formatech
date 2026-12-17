"""Buracos da escala, visões, "+" do calendário, lote e edição na linha."""
import re
from datetime import date
from types import SimpleNamespace
from unittest import mock

from django.contrib.messages import get_messages
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from acesso.models import Usuario
from cadastros.models import Ciclo, Formador, Tema
from cronograma import avisos, services
from cronograma.models import Formacao

URL = reverse("cronograma:cronograma")
URL_LOTE = reverse("cronograma:alterar_situacao_em_lote")


# ---------- Buracos: regra pura, sem banco (NFM001) ----------

def _tema(pk, nome, tipo="apostila"):
    return SimpleNamespace(pk=pk, nome=nome, tipo=tipo)


def _formador(pk, nome):
    return SimpleNamespace(pk=pk, nome=nome)


def _formacao(dia, tema=None, formador=None, situacao="prevista"):
    return SimpleNamespace(
        data=date(2027, 3, dia),
        tema=tema,
        formador=formador,
        formador_id=formador.pk if formador else None,
        situacao=situacao,
        titulo=tema.nome if tema else "Sem tema",
    )


class EncontrarBuracosTests(SimpleTestCase):
    def setUp(self):
        self.kerigma = _tema(1, "Kerigma")
        self.oracao = _tema(2, "Oração")
        self.ana = _formador(1, "Ana")
        self.bia = _formador(2, "Bia")

    def codigos(self, formacoes, temas_sem_data=()):
        return [buraco.codigo for buraco in avisos.encontrar_buracos(formacoes, list(temas_sem_data))]

    def test_escala_completa_nao_tem_buraco(self):
        formacoes = [_formacao(6, self.kerigma, self.ana), _formacao(13, self.oracao, self.bia)]
        self.assertEqual(avisos.encontrar_buracos(formacoes, []), [])

    def test_prevista_sem_formador(self):
        formacao = _formacao(6, self.kerigma)
        buracos = avisos.encontrar_buracos([formacao], [])
        self.assertEqual([b.codigo for b in buracos], [avisos.SEM_FORMADOR])
        self.assertIs(buracos[0].formacao, formacao)
        self.assertIn("06/03", buracos[0].mensagem)

    def test_realizada_ou_cancelada_sem_formador_nao_e_buraco(self):
        formacoes = [_formacao(6, self.kerigma, situacao="realizada"), _formacao(13, self.oracao, situacao="cancelada")]
        self.assertEqual(self.codigos(formacoes), [])

    def test_tema_da_apostila_sem_data(self):
        buracos = avisos.encontrar_buracos([], [self.kerigma])
        self.assertEqual([b.codigo for b in buracos], [avisos.TEMA_SEM_DATA])
        self.assertIs(buracos[0].tema, self.kerigma)

    def test_tema_repetido_na_turma_aponta_a_segunda(self):
        primeira = _formacao(6, self.kerigma, self.ana)
        segunda = _formacao(13, self.kerigma, self.bia)
        buracos = avisos.encontrar_buracos([primeira, segunda], [])
        self.assertEqual([b.codigo for b in buracos], [avisos.TEMA_REPETIDO])
        self.assertIs(buracos[0].formacao, segunda)

    def test_repeticao_com_cancelada_ou_opcional_nao_conta(self):
        dinamica = _tema(3, "Dinâmica", tipo="opcional")
        formacoes = [
            _formacao(6, self.kerigma, self.ana, situacao="cancelada"),
            _formacao(13, self.kerigma, self.bia),
            _formacao(20, dinamica, self.ana),
            _formacao(27, dinamica, self.bia),
        ]
        self.assertEqual(self.codigos(formacoes), [])

    def test_formador_com_duas_formacoes_seguidas(self):
        formacoes = [_formacao(6, self.kerigma, self.ana), _formacao(13, self.oracao, self.ana)]
        buracos = avisos.encontrar_buracos(formacoes, [])
        self.assertEqual([b.codigo for b in buracos], [avisos.FORMADOR_SEGUIDO])
        self.assertIn("Ana", buracos[0].mensagem)

    def test_seguidas_ignora_a_cancelada_do_meio(self):
        formacoes = [
            _formacao(6, self.kerigma, self.ana),
            _formacao(13, self.oracao, self.bia, situacao="cancelada"),
            _formacao(20, self.oracao, self.ana),
        ]
        self.assertEqual(self.codigos(formacoes), [avisos.FORMADOR_SEGUIDO])

    def test_alternando_formadores_nao_e_seguido(self):
        formacoes = [_formacao(6, self.kerigma, self.ana), _formacao(13, self.oracao, self.bia), _formacao(20, None, self.ana)]
        self.assertEqual(self.codigos(formacoes), [])

    def test_buraco_e_um_aviso(self):
        # RN001: mesmo tipo dos avisos da escalação; não é exceção.
        self.assertIsInstance(avisos.encontrar_buracos([], [self.kerigma])[0], avisos.Aviso)


# ---------- Com banco ----------

class Cenario:
    def setUp(self):
        super().setUp()
        self.ciclo = Ciclo.objects.create(nome="Perseverança 2027", inicio=date(2027, 2, 1), fim=date(2027, 12, 15))
        self.kerigma = Tema.objects.create(nome="Kerigma", tipo=Tema.Tipo.APOSTILA, rotulo="1")
        self.ana = Formador.objects.create(nome="Ana", inicio_servico=date(2020, 1, 1), ff1=True)
        self.bia = Formador.objects.create(nome="Bia", inicio_servico=date(2020, 1, 1), ff1=True)
        self.coord = Usuario.objects.create_user(username="coord", password="x", perfil=Usuario.Perfil.COORDENADOR)
        self.client.force_login(self.coord)

    def formacao(self, dia, mes=3, **campos):
        return Formacao.objects.create(data=date(2027, mes, dia), **campos)

    def mensagens(self, resposta):
        return [str(m) for m in get_messages(resposta.wsgi_request)]


class BuracosDaTurmaTests(Cenario, TestCase):
    def test_sem_turma_nao_tem_buraco(self):
        self.assertEqual(services.buracos_da_turma(None), [])

    def test_escala_completa(self):
        self.formacao(6, tema=self.kerigma, formador=self.ana)
        self.assertEqual(services.buracos_da_turma(self.ciclo), [])

    def test_junta_cobertura_e_formacoes(self):
        oracao = Tema.objects.create(nome="Oração", tipo=Tema.Tipo.APOSTILA, rotulo="2")
        self.formacao(6, tema=self.kerigma)
        codigos = [b.codigo for b in services.buracos_da_turma(self.ciclo)]
        self.assertEqual(codigos, [avisos.SEM_FORMADOR, avisos.TEMA_SEM_DATA])
        self.assertEqual(services.buracos_da_turma(self.ciclo)[1].tema, oracao)

    def test_cronograma_mostra_buracos_com_link_para_resolver(self):
        formacao = self.formacao(6, tema=self.kerigma)
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk})
        self.assertContains(resposta, "Aviso: a escala de Perseverança 2027 tem 1 buraco.")
        self.assertNotContains(resposta, "dá para publicar assim mesmo")
        self.assertContains(resposta, '<details class="buracos">')  # recolhido: a setinha abre
        self.assertContains(resposta, reverse("cronograma:escalar_formador", args=[formacao.pk]))
        self.assertNotContains(resposta, "Escala completa")

    def test_cronograma_sem_buraco_mostra_escala_completa(self):
        self.formacao(6, tema=self.kerigma, formador=self.ana)
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk})
        self.assertContains(resposta, "Escala completa")
        self.assertNotContains(resposta, "buraco")

    def test_exportacao_avisa_antes_do_texto_sem_bloquear(self):
        self.formacao(6, tema=self.kerigma)
        self.formacao(13, tema=self.kerigma, formador=self.ana)
        resposta = self.client.get(reverse("cronograma:exportar"), {"mes": "2027-03"})
        conteudo = resposta.content.decode()
        self.assertContains(resposta, "Aviso: a escala de Perseverança 2027 tem 2 buracos.")
        self.assertContains(resposta, "Copiar")  # RN001: aviso, não bloqueio.
        self.assertLess(conteudo.index("tem 2 buracos"), conteudo.index('id="texto"'))

    def test_exportacao_de_mes_vazio_mostra_tela_vazia(self):
        resposta = self.client.get(reverse("cronograma:exportar"), {"mes": "2027-04"})
        self.assertContains(resposta, "Nenhuma formação em abril de 2027")
        self.assertNotContains(resposta, 'id="texto"')


class VisoesTests(Cenario, TestCase):
    def test_padrao_e_o_calendario(self):
        self.formacao(6, tema=self.kerigma)
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk})
        self.assertEqual(resposta.context["visao"], "calendario")
        self.assertNotContains(resposta, "data-lote")

    def test_lista_continua_a_um_clique(self):
        self.formacao(6, tema=self.kerigma)
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "visao": "lista"})
        self.assertContains(resposta, "data-lote")
        self.assertNotContains(resposta, 'class="cal')

    def test_calendario_abre_no_mes_da_turma_e_mostra_as_formacoes(self):
        self.formacao(6, mes=2, tema=self.kerigma)
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "visao": "calendario"})
        self.assertEqual(resposta.context["visao"], "calendario")
        self.assertContains(resposta, "Fevereiro de 2027")
        self.assertContains(resposta, 'popovertarget="formacao-')
        self.assertNotContains(resposta, "data-lote")

    def test_visao_desconhecida_cai_no_calendario(self):
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "visao": "grade"})
        self.assertEqual(resposta.context["visao"], "calendario")

    def test_links_das_visoes_preservam_turma_e_ordem(self):
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "ordem": "-data"})
        calendario = next(v for v in resposta.context["visoes"] if v["chave"] == "calendario")
        self.assertIn(f"ciclo={self.ciclo.pk}", calendario["url"])
        self.assertIn("ordem=-data", calendario["url"])
        self.assertIn("visao=calendario", calendario["url"])

    def links_do_mes(self, resposta):
        """{anterior|proximo|hoje: href} dos links de mês do calendário (data-mes-link)."""
        html = resposta.content.decode()
        return {nome: href.replace("&amp;", "&") for href, nome in re.findall(r'href="([^"]*)" data-mes-link="(\w+)"', html)}

    def test_navegacao_do_mes_preserva_turma_e_visao(self):
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "visao": "calendario", "mes": "2027-05"})
        links = self.links_do_mes(resposta)
        self.assertContains(resposta, "Maio de 2027")
        self.assertIn("mes=2027-06", links["proximo"])
        self.assertIn("visao=calendario", links["proximo"])
        self.assertIn(f"ciclo={self.ciclo.pk}", links["anterior"])

    def test_calendario_com_blocos_que_o_js_troca_e_titulo_h3(self):
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "visao": "calendario", "mes": "2027-05"})
        self.assertContains(resposta, 'id="calendario" data-calendario data-troca-mes', count=1)
        self.assertContains(resposta, 'id="cartoes-calendario" data-troca-mes', count=1)
        self.assertContains(resposta, '<h3 id="cal-t">')

    def test_links_de_mes_descartam_data_e_tema(self):
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "visao": "calendario", "data": "2027-05-08", "tema": "1"})
        for href in self.links_do_mes(resposta).values():
            self.assertNotIn("data=", href)
            self.assertNotIn("tema=", href)

    def test_sem_turma_na_url_o_filtro_vem_com_a_turma_em_uso(self):
        resposta = self.client.get(URL)
        self.assertEqual(resposta.context["ciclo"], self.ciclo)
        self.assertContains(resposta, f'<option value="{self.ciclo.pk}" selected>')

    @mock.patch("cronograma.views.timezone.localdate", return_value=date(2026, 12, 16))
    def test_voltar_para_hoje_vai_ao_mes_de_hoje_mesmo_fora_da_turma(self, _hoje):
        # A turma começa em fevereiro/2027; hoje é dezembro/2026, fora dela.
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "visao": "calendario", "mes": "2027-05"})
        url_hoje = self.links_do_mes(resposta)["hoje"].removesuffix("#calendario")
        self.assertIn("mes=2026-12", url_hoje)
        self.assertIn(f"ciclo={self.ciclo.pk}", url_hoje)
        destino = self.client.get(URL + url_hoje)
        self.assertContains(destino, "Dezembro de 2026")
        self.assertNotContains(destino, "Voltar para hoje")


class AgendarPeloCalendarioTests(Cenario, TestCase):
    def test_data_na_url_preenche_o_form_e_abre_o_dialogo(self):
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "data": "2027-03-06"})
        self.assertEqual(resposta.context["form"]["data"].value(), date(2027, 3, 6))
        self.assertContains(resposta, 'id="dlg-agendar" aria-labelledby="t-agendar" data-aberto')
        self.assertContains(resposta, 'value="2027-03-06"')

    def test_data_sem_turma_abre_a_turma_daquela_data(self):
        Ciclo.objects.create(nome="2028", inicio=date(2028, 1, 1), fim=date(2028, 12, 31))
        resposta = self.client.get(URL, {"data": "2028-03-04"})
        self.assertEqual(resposta.context["ciclo"].nome, "2028")

    def test_data_invalida_e_ignorada(self):
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "data": "2027-02-31"})
        self.assertNotIn("data", resposta.context["form"].initial)
        self.assertNotContains(resposta, "data-aberto")

    def test_tema_na_url_preenche_o_tema(self):
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "tema": self.kerigma.pk})
        self.assertEqual(str(resposta.context["form"]["tema_id"].value()), str(self.kerigma.pk))
        self.assertContains(resposta, "data-aberto")

    def test_erro_no_agendamento_reabre_o_dialogo(self):
        resposta = self.client.post(URL, {"data": "1990-01-01"})
        self.assertContains(resposta, "data-aberto")

    def test_botao_agendar_tem_atalho(self):
        self.assertContains(self.client.get(URL), 'data-atalho="novo"')

    def test_coordenador_ve_o_mais_em_cada_dia(self):
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "visao": "calendario", "mes": "2027-03"})
        self.assertContains(resposta, f'href="{URL}?data=2027-03-06"')

    def test_inicio_do_coordenador_tem_o_mais(self):
        resposta = self.client.get(reverse("acesso:home"))
        self.assertContains(resposta, 'class="cal-mais"')

    def test_inicio_do_formador_nao_tem_o_mais(self):
        formador = Usuario.objects.create_user(username="f", password="x", perfil=Usuario.Perfil.FORMADOR)
        self.client.force_login(formador)
        resposta = self.client.get(reverse("acesso:home"))
        self.assertContains(resposta, 'class="cal')
        self.assertNotContains(resposta, "cal-mais")


class SituacaoEmLoteTests(Cenario, TestCase):
    def setUp(self):
        super().setUp()
        self.a = self.formacao(6, tema=self.kerigma, formador=self.ana)
        self.b = self.formacao(13, formador=self.bia)
        self.volta = f"{URL}?ciclo={self.ciclo.pk}&ordem=-data"

    def postar(self, ids, situacao="realizada", **extra):
        return self.client.post(URL_LOTE, {"ids": ids, "situacao": situacao, "next": self.volta, **extra})

    def situacoes(self):
        return [f.situacao for f in Formacao.objects.order_by("data")]

    def test_marca_as_selecionadas_e_volta_para_a_mesma_tela(self):
        resposta = self.postar([self.a.pk, self.b.pk])
        self.assertRedirects(resposta, self.volta, fetch_redirect_response=False)
        self.assertEqual(self.situacoes(), ["realizada", "realizada"])
        self.assertEqual(self.mensagens(resposta), ["2 formações marcadas como realizadas."])

    def test_cancelar_uma(self):
        resposta = self.postar([self.b.pk], situacao="cancelada")
        self.assertEqual(self.situacoes(), ["prevista", "cancelada"])
        self.assertEqual(self.mensagens(resposta), ["1 formação marcada como cancelada."])

    def test_id_inexistente_e_contado_e_os_outros_mudam(self):
        resposta = self.postar([self.a.pk, 999999, "abc"])
        self.assertEqual(self.situacoes(), ["realizada", "prevista"])
        self.assertEqual(
            self.mensagens(resposta),
            ["1 formação marcada como realizada.", "1 formação não foi encontrada."],
        )

    def test_nenhum_selecionado(self):
        resposta = self.postar([])
        self.assertEqual(self.mensagens(resposta), ["Nenhum item selecionado."])
        self.assertEqual(self.situacoes(), ["prevista", "prevista"])

    def test_situacao_invalida_nao_muda_nada(self):
        resposta = self.postar([self.a.pk], situacao="adiada")
        self.assertEqual(self.mensagens(resposta), ["Selecione uma situação válida."])
        self.assertEqual(self.situacoes(), ["prevista", "prevista"])

    def test_tudo_ou_nada_nfr001(self):
        original = services.alterar_situacao
        chamadas = []

        def falha_na_segunda(formacao_id, situacao):
            chamadas.append(formacao_id)
            if len(chamadas) == 2:
                raise ValidationError("Falhou.")
            return original(formacao_id, situacao)

        with mock.patch.object(services, "alterar_situacao", side_effect=falha_na_segunda):
            resposta = self.postar([self.a.pk, self.b.pk])
        self.assertEqual(self.mensagens(resposta), ["Falhou."])
        self.assertEqual(self.situacoes(), ["prevista", "prevista"])

    def test_next_de_outro_site_e_ignorado(self):
        resposta = self.client.post(URL_LOTE, {"ids": [self.a.pk], "situacao": "realizada", "next": "https://exemplo.com/"})
        self.assertRedirects(resposta, URL, fetch_redirect_response=False)

    def test_formador_nao_pode(self):
        formador = Usuario.objects.create_user(username="f", password="x", perfil=Usuario.Perfil.FORMADOR)
        self.client.force_login(formador)
        self.assertEqual(self.postar([self.a.pk]).status_code, 403)
        self.assertEqual(self.situacoes(), ["prevista", "prevista"])

    def test_so_aceita_post(self):
        self.assertEqual(self.client.get(URL_LOTE).status_code, 405)

    def test_lista_tem_lote_e_nao_tem_mais_o_select_por_linha(self):
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "visao": "lista"})
        self.assertContains(resposta, f'formaction="{URL_LOTE}"', count=2)
        self.assertContains(resposta, 'data-confirmar=')
        self.assertNotContains(resposta, "Atualizar situação")


class EdicaoNaLinhaTests(Cenario, TestCase):
    def setUp(self):
        super().setUp()
        self.f = self.formacao(6, tema=self.kerigma, formador=self.ana)
        self.url = reverse("cronograma:editar_formacao", args=[self.f.pk])
        self.volta = f"{URL}?ciclo={self.ciclo.pk}&visao=lista&ordem=-data"

    def test_lista_tem_a_linha_de_edicao_ligada_ao_form_de_fora(self):
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "visao": "lista"})
        self.assertContains(resposta, "data-linha-form")
        self.assertContains(resposta, f'<form id="f-linha-{self.f.pk}" method="post" action="{self.url}" hidden>')
        self.assertContains(resposta, f'form="f-linha-{self.f.pk}"')

    def test_salvar_volta_para_a_url_de_onde_veio(self):
        resposta = self.client.post(self.url, {"data": "2027-03-13", "tema_id": "", "descricao": " Oração ", "next": self.volta})
        self.assertRedirects(resposta, self.volta, fetch_redirect_response=False)
        self.f.refresh_from_db()
        self.assertEqual((self.f.data, self.f.tema, self.f.descricao), (date(2027, 3, 13), None, "Oração"))
        self.assertEqual(self.f.formador, self.ana)  # RN007: a edição não mexe no formador.

    def test_sem_next_volta_para_o_cronograma_da_turma(self):
        resposta = self.client.post(self.url, {"data": "2027-03-13", "tema_id": self.kerigma.pk})
        self.assertRedirects(resposta, f"{URL}?ciclo={self.ciclo.pk}", fetch_redirect_response=False)

    def test_next_de_outro_site_e_ignorado(self):
        resposta = self.client.post(self.url, {"data": "2027-03-13", "next": "//exemplo.com/"})
        self.assertRedirects(resposta, f"{URL}?ciclo={self.ciclo.pk}", fetch_redirect_response=False)

    def test_erro_mostra_a_pagina_de_edicao_guardando_o_next(self):
        resposta = self.client.post(self.url, {"data": "1990-01-01", "next": self.volta})
        self.assertEqual(resposta.status_code, 200)
        self.assertTemplateUsed(resposta, "cronograma/editar_formacao.html")
        self.assertContains(resposta, 'name="next"')
        self.assertContains(resposta, f'href="{self.volta.replace("&", "&amp;")}"')


class TelasVaziasTests(Cenario, TestCase):
    def test_cronograma_primeiro_uso_convida_a_agendar(self):
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk})
        self.assertContains(resposta, "Agendar a primeira formação")
        self.assertContains(resposta, 'commandfor="dlg-agendar"')

    def test_cronograma_sem_turma_pede_para_escolher(self):
        Ciclo.objects.all().delete()
        Ciclo.objects.create(nome="Antiga", inicio=date(2001, 1, 1), fim=date(2001, 12, 31))
        resposta = self.client.get(URL)
        self.assertContains(resposta, "Escolha uma turma")

    def test_cobertura_carga_e_historico_usam_a_tela_vazia(self):
        Ciclo.objects.all().delete()
        for url in (f"{URL}?visao=cobertura", reverse("cronograma:carga"), reverse("cronograma:historico")):
            with self.subTest(url):
                self.assertContains(self.client.get(url), "vazio-tela")


class BotaoExportarTests(Cenario, TestCase):
    URL_EXPORTAR = reverse("cronograma:exportar")

    def test_cronograma_leva_o_mes_do_calendario(self):
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "visao": "calendario", "mes": "2027-05"})
        self.assertContains(resposta, f'href="{self.URL_EXPORTAR}?mes=2027-05">Exportar o mês')

    def test_na_lista_leva_o_mes_em_que_o_calendario_abriria(self):
        # Turma fora de andamento: o calendário abriria no primeiro mês dela.
        antiga = Ciclo.objects.create(nome="Antiga", inicio=date(2001, 3, 1), fim=date(2001, 12, 31))
        resposta = self.client.get(URL, {"ciclo": antiga.pk})
        self.assertContains(resposta, f'href="{self.URL_EXPORTAR}?mes=2001-03">Exportar o mês')

    def test_sem_turma_vai_sem_mes(self):
        Ciclo.objects.all().delete()
        self.assertContains(self.client.get(URL), f'href="{self.URL_EXPORTAR}">Exportar o mês')

    def test_exportacao_volta_ao_cronograma_da_turma(self):
        resposta = self.client.get(self.URL_EXPORTAR, {"mes": "2027-03"})
        self.assertContains(resposta, f'href="{URL}?ciclo={self.ciclo.pk}"')
        self.assertContains(resposta, "Voltar ao cronograma")

    def test_exportacao_sem_turma_volta_ao_cronograma(self):
        resposta = self.client.get(self.URL_EXPORTAR, {"mes": "2001-03"})
        self.assertContains(resposta, f'<a class="voltar" href="{URL}">')


class FiltroAutomaticoTests(Cenario, TestCase):
    def test_turma_filtra_sozinha_e_o_botao_fica_para_quem_nao_tem_js(self):
        html = self.client.get(URL, {"ciclo": self.ciclo.pk}).content.decode()
        self.assertIn('<form method="get" class="filtro" aria-label="Consultar por turma" data-filtro-auto>', html)
        self.assertIn("data-filtro-botao", html)
        self.assertIn("core/filtro.js", html)

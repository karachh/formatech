"""Abas do módulo Perseverantes: Lista (cadastros) e Frequência (presenca)."""
import re
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from acesso.models import Usuario
from cadastros.models import Ciclo, Formador

LISTA = reverse("cadastros:perseverantes")
FREQ = reverse("presenca:frequencia")
HOJE = timezone.localdate()


def _abas(resposta):
    """Os links (href, atual?) do nav de abas, na ordem."""
    html = resposta.content.decode()
    nav = re.search(r'<nav class="visoes abas-modulo" aria-label="Telas de perseverantes">(.*?)</nav>', html, re.S)
    assert nav, "nav de abas não encontrado"
    return [
        (href.replace("&amp;", "&"), "aria-current" in resto)
        for href, resto in re.findall(r'<a href="([^"]*)"([^>]*)>', nav.group(1))
    ]


class AbasPerseverantesTests(TestCase):
    def setUp(self):
        self.coord = Usuario.objects.create_user(username="c", password="x", perfil=Usuario.Perfil.COORDENADOR)
        self.client.force_login(self.coord)

    def _turma(self):
        return Ciclo.objects.create(nome="Atual", inicio=HOJE - timedelta(days=30), fim=HOJE + timedelta(days=200))

    def test_lista_mostra_as_duas_abas_com_lista_marcada(self):
        turma = self._turma()
        abas = _abas(self.client.get(LISTA, {"ciclo": turma.pk}))
        self.assertEqual([atual for _, atual in abas], [True, False])
        self.assertTrue(abas[0][0].startswith(LISTA))
        self.assertTrue(abas[1][0].startswith(FREQ))

    def test_frequencia_mostra_as_duas_abas_com_frequencia_marcada(self):
        turma = self._turma()
        abas = _abas(self.client.get(FREQ, {"ciclo": turma.pk}))
        self.assertEqual([atual for _, atual in abas], [False, True])
        self.assertTrue(abas[0][0].startswith(LISTA))
        self.assertTrue(abas[1][0].startswith(FREQ))

    def test_links_levam_turma_e_responsavel(self):
        turma = self._turma()
        for url in (LISTA, FREQ):
            with self.subTest(url=url):
                abas = _abas(self.client.get(url, {"ciclo": turma.pk, "responsavel": "sem"}))
                self.assertEqual(
                    [href for href, _ in abas],
                    [f"{LISTA}?ciclo={turma.pk}&responsavel=sem", f"{FREQ}?ciclo={turma.pk}&responsavel=sem"],
                )

    def test_lista_sem_escolha_de_responsavel_leva_so_a_turma(self):
        # Na Lista, sem escolha vale "todos"; a Frequência aplica o padrão dela (formador abre em "meus").
        turma = self._turma()
        abas = _abas(self.client.get(LISTA, {"ciclo": turma.pk}))
        self.assertEqual([href for href, _ in abas], [f"{LISTA}?ciclo={turma.pk}", f"{FREQ}?ciclo={turma.pk}"])

    def test_sem_turma_os_links_nao_levam_parametro_vazio(self):
        # Só turma passada (sem turma de hoje nem próxima): a Lista abre sem turma escolhida.
        Ciclo.objects.create(nome="Passada", inicio=HOJE - timedelta(days=300), fim=HOJE - timedelta(days=100))
        abas = _abas(self.client.get(LISTA))
        self.assertEqual([href for href, _ in abas], [LISTA, FREQ])

    def test_frequencia_sem_turma_cadastrada_leva_so_o_responsavel(self):
        abas = _abas(self.client.get(FREQ))
        self.assertEqual([href for href, _ in abas], [f"{LISTA}?responsavel=todos", f"{FREQ}?responsavel=todos"])
        for href, _ in abas:
            self.assertNotIn("ciclo=", href)
            self.assertNotRegex(href, r"=(&|$)")

    def test_formador_tambem_ve_as_abas(self):
        turma = self._turma()
        usuario = Usuario.objects.create_user(username="f", password="x", perfil=Usuario.Perfil.FORMADOR)
        Formador.objects.create(nome="Marina", inicio_servico=HOJE, usuario=usuario)
        self.client.force_login(usuario)
        lista = _abas(self.client.get(LISTA, {"ciclo": turma.pk}))
        self.assertEqual([atual for _, atual in lista], [True, False])
        # Na frequência o formador abre em "meus", e as abas levam isso para a Lista.
        freq = _abas(self.client.get(FREQ, {"ciclo": turma.pk}))
        self.assertEqual([atual for _, atual in freq], [False, True])
        self.assertEqual(freq[0][0], f"{LISTA}?ciclo={turma.pk}&responsavel=meus")


def _seletores_de_turma(resposta):
    return re.findall(r'<select name="ciclo"', resposta.content.decode())


class TurmaUnicaTests(TestCase):
    """A turma é escolhida uma vez, acima das abas, e vale para as duas."""

    def setUp(self):
        self.client.force_login(Usuario.objects.create_user(username="c", password="x", perfil=Usuario.Perfil.COORDENADOR))
        self.antiga = Ciclo.objects.create(nome="Antiga", inicio=HOJE - timedelta(days=400), fim=HOJE - timedelta(days=200))
        self.atual = Ciclo.objects.create(nome="Atual", inicio=HOJE - timedelta(days=30), fim=HOJE + timedelta(days=200))
        # A mais recente da lista, mas ainda não começou: não pode ser o padrão.
        self.futura = Ciclo.objects.create(nome="Futura", inicio=HOJE + timedelta(days=300), fim=HOJE + timedelta(days=500))

    def test_um_so_seletor_de_turma_antes_das_abas(self):
        for url in (LISTA, FREQ):
            with self.subTest(url=url):
                resposta = self.client.get(url)
                html = resposta.content.decode()
                self.assertEqual(len(_seletores_de_turma(resposta)), 1)
                self.assertLess(html.index('<select name="ciclo"'), html.index('aria-label="Telas de perseverantes"'))

    def test_as_duas_abas_abrem_na_turma_em_andamento(self):
        for url in (LISTA, FREQ):
            with self.subTest(url=url):
                html = self.client.get(url).content.decode()
                self.assertIn(f'<option value="{self.atual.pk}" selected>', html)

    def test_frequencia_sem_turma_em_andamento_abre_na_mais_recente(self):
        self.atual.delete()
        resposta = self.client.get(FREQ)
        self.assertEqual(resposta.context["ciclo_id"], self.futura.pk)

    def test_lista_sem_turma_em_andamento_nem_proxima_pede_para_escolher(self):
        self.atual.delete()
        self.futura.delete()
        html = self.client.get(LISTA).content.decode()
        self.assertInHTML('<option value="">Selecione uma turma</option>', html)

    def test_trocar_a_turma_fica_na_aba_e_mantem_responsavel_e_ordem(self):
        for url in (LISTA, FREQ):
            with self.subTest(url=url):
                html = self.client.get(url, {"ciclo": self.antiga.pk, "responsavel": "sem", "ordem": "-nome"}).content.decode()
                seletor = html[html.index('<form method="get" action='):html.index('aria-label="Telas de perseverantes"')]
                self.assertIn(f'action="{url}"', seletor)
                self.assertIn('data-atalho="busca"', seletor)
                self.assertIn('<option value="sem" selected>', seletor)
                self.assertIn('<input type="hidden" name="ordem" value="-nome">', seletor)

    def test_turma_e_responsavel_no_mesmo_filtro_antes_do_switch(self):
        for url in (LISTA, FREQ):
            with self.subTest(url=url):
                html = self.client.get(url, {"ciclo": self.antiga.pk}).content.decode()
                inicio = html.index('<form method="get" action=')
                filtro = html[inicio:html.index("</form>", inicio)]
                self.assertIn(f'<option value="{self.antiga.pk}" selected>', filtro)
                self.assertIn('<select name="responsavel" id="responsavel">', filtro)
                self.assertEqual(html.count('name="responsavel"'), 1)
                self.assertLess(html.index('name="responsavel"'), html.index('aria-label="Telas de perseverantes"'))

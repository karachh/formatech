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
        # Turma futura: a Lista abre sem turma escolhida.
        Ciclo.objects.create(nome="Futura", inicio=HOJE + timedelta(days=10), fim=HOJE + timedelta(days=200))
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

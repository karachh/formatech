"""Ordenar tabelas pelo título da coluna."""
from datetime import date
from types import SimpleNamespace as Item

from django.template import Context, Template
from django.test import RequestFactory, SimpleTestCase

from core.ordenacao import ordenar

COLUNAS = {
    "nome": lambda item: item.nome,
    "data": lambda item: item.data,
    "ativo": lambda item: item.ativo,
}


def nomes(itens):
    return [item.nome for item in itens]


class OrdenarTests(SimpleTestCase):
    def setUp(self):
        self.itens = [
            Item(nome="bruna", data=date(2026, 3, 1), ativo=False),
            Item(nome="Álvaro", data=None, ativo=True),
            Item(nome="Camila", data=date(2026, 1, 1), ativo=True),
        ]

    def test_ordem_alfabetica_ignora_acento_e_maiuscula(self):
        lista, ordem = ordenar(self.itens, "nome", COLUNAS)
        self.assertEqual(nomes(lista), ["Álvaro", "bruna", "Camila"])
        self.assertEqual(ordem, "nome")

    def test_menos_inverte_a_ordem(self):
        lista, ordem = ordenar(self.itens, "-nome", COLUNAS)
        self.assertEqual(nomes(lista), ["Camila", "bruna", "Álvaro"])
        self.assertEqual(ordem, "-nome")

    def test_vazios_ficam_no_fim_nas_duas_direcoes(self):
        self.assertEqual(nomes(ordenar(self.itens, "data", COLUNAS)[0]), ["Camila", "bruna", "Álvaro"])
        self.assertEqual(nomes(ordenar(self.itens, "-data", COLUNAS)[0]), ["bruna", "Camila", "Álvaro"])

    def test_sim_vem_antes_do_nao_e_empate_mantem_a_ordem(self):
        self.assertEqual(nomes(ordenar(self.itens, "ativo", COLUNAS)[0]), ["Álvaro", "Camila", "bruna"])

    def test_coluna_desconhecida_usa_o_padrao_ou_deixa_como_veio(self):
        self.assertEqual(ordenar(self.itens, "senha", COLUNAS, padrao="nome")[1], "nome")
        lista, ordem = ordenar(self.itens, "senha", COLUNAS)
        self.assertEqual((nomes(lista), ordem), (["bruna", "Álvaro", "Camila"], ""))


class TagColunaTests(SimpleTestCase):
    def renderizar(self, url, **contexto):
        request = RequestFactory().get(url)
        modelo = Template('{% load ordenacao %}{% coluna "nome" "Nome" %}')
        return modelo.render(Context({"request": request, **contexto}))

    def test_sem_ordem_o_link_pede_a_z_e_preserva_os_filtros(self):
        html = self.renderizar("/x/?ciclo=3")
        self.assertIn('aria-sort="none"', html)
        self.assertIn("?ciclo=3&amp;ordem=nome", html)

    def test_ordenado_de_a_a_z_o_link_inverte(self):
        html = self.renderizar("/x/?ordem=nome", ordem_aplicada="nome")
        self.assertIn('aria-sort="ascending"', html)
        self.assertIn("ordem=-nome", html)

    def test_a_ordem_aplicada_pela_view_vale_mais_que_a_pedida(self):
        html = self.renderizar("/x/?ordem=senha", ordem_aplicada="-nome")
        self.assertIn('aria-sort="descending"', html)

"""Temas da carga inicial sem caixa alta: a migração troca só o que ainda está igual à carga."""
import csv
import importlib

from django.apps import apps
from django.test import SimpleTestCase, TestCase

from cadastros.management.commands.carregar_temas import ARQUIVO
from cadastros.models import Tema

migracao = importlib.import_module("cadastros.migrations.0007_temas_sem_caixa_alta")


class MigracaoTests(TestCase):
    def test_troca_o_nome_da_carga(self):
        Tema.objects.create(nome="SAGRADA TRADIÇÃO")
        migracao.tirar_caixa_alta(apps, None)
        self.assertTrue(Tema.objects.filter(nome="Sagrada Tradição").exists())
        self.assertFalse(Tema.objects.filter(nome="SAGRADA TRADIÇÃO").exists())

    def test_tema_renomeado_a_mao_fica_como_esta(self):
        Tema.objects.create(nome="Tradição da Igreja")
        migracao.tirar_caixa_alta(apps, None)
        self.assertTrue(Tema.objects.filter(nome="Tradição da Igreja").exists())

    def test_novo_nome_ja_cadastrado_nao_duplica(self):
        Tema.objects.create(nome="SAGRADA TRADIÇÃO")
        Tema.objects.create(nome="Sagrada Tradição")
        migracao.tirar_caixa_alta(apps, None)
        self.assertEqual(Tema.objects.filter(nome__in=["SAGRADA TRADIÇÃO", "Sagrada Tradição"]).count(), 2)

    def test_volta_para_a_caixa_alta(self):
        Tema.objects.create(nome="Sagrada Tradição")
        migracao.voltar_caixa_alta(apps, None)
        self.assertTrue(Tema.objects.filter(nome="SAGRADA TRADIÇÃO").exists())


class CargaInicialTests(SimpleTestCase):
    def test_o_csv_ja_vem_sem_caixa_alta(self):
        with open(ARQUIVO, encoding="utf-8") as arquivo:
            nomes = [linha["nome"] for linha in csv.DictReader(arquivo, delimiter=";")]
        self.assertTrue(nomes)
        self.assertEqual([nome for nome in nomes if nome.isupper()], [])

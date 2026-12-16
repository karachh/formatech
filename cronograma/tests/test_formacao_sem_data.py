from datetime import date

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from cadastros.tests.test_tela_ciclos import ComoCoordenador
from cronograma import services
from cronograma.models import Compromisso, Formacao
from cronograma.tests.test_compromisso import ComTurma

URL = reverse("cronograma:cronograma")


class ServicoFormacaoSemDataTests(ComTurma, TestCase):
    def test_agenda_sem_data(self):
        formacao = services.agendar_formacao(data=None, tema_id=None, formador_id=None, descricao="Oração")
        self.assertIsNone(formacao.data)
        self.assertIsNone(services.ciclo_da_formacao(formacao))
        self.assertEqual(str(formacao), "Sem data · Oração")

    def test_data_fora_de_turma_continua_recusada(self):
        with self.assertRaises(ValidationError):
            services.agendar_formacao(data=date(2028, 1, 10), tema_id=None, formador_id=None)

    def test_editar_pode_tirar_e_por_a_data(self):
        formacao = Formacao.objects.create(data=date(2027, 3, 6))
        services.editar_formacao(formacao.pk, None, None)
        formacao.refresh_from_db()
        self.assertIsNone(formacao.data)

        services.editar_formacao(formacao.pk, date(2027, 4, 3), None)
        formacao.refresh_from_db()
        self.assertEqual(formacao.data, date(2027, 4, 3))

    def test_banco_recusa_realizada_sem_data(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Formacao.objects.create(data=None, situacao=Formacao.Situacao.REALIZADA)

    def test_nao_marca_realizada_sem_data(self):
        formacao = Formacao.objects.create(data=None)
        with self.assertRaises(ValidationError):
            services.alterar_situacao(formacao.pk, Formacao.Situacao.REALIZADA)
        formacao.refresh_from_db()
        self.assertEqual(formacao.situacao, Formacao.Situacao.PREVISTA)

    def test_nao_tira_a_data_de_realizada(self):
        formacao = Formacao.objects.create(data=date(2027, 3, 6), situacao=Formacao.Situacao.REALIZADA)
        with self.assertRaises(ValidationError):
            services.editar_formacao(formacao.pk, None, None)
        formacao.refresh_from_db()
        self.assertEqual(formacao.data, date(2027, 3, 6))

    def test_sem_data_fica_fora_da_turma(self):
        Formacao.objects.create(data=None)
        self.assertEqual(services.listar_formacoes_do_ciclo(self.ciclo), [])
        self.assertEqual(services.numero_de_formacoes_do_ciclo(self.ciclo), 0)


class TelaSemDataTests(ComoCoordenador, ComTurma, TestCase):
    def test_agenda_formacao_sem_data_e_vai_para_o_quadro(self):
        resposta = self.client.post(URL, {"data": "", "tema_id": "", "formador_id": "", "descricao": "Oração"})
        self.assertIsNone(Formacao.objects.get().data)
        self.assertRedirects(resposta, f"{URL}#sem-data", fetch_redirect_response=False)

    def test_agendar_data_abre_dialogo_preenchido_de_cada_item(self):
        formacao = Formacao.objects.create(data=None, descricao="Oração")
        compromisso = Compromisso.objects.create(descricao="Retiro", local="Chácara", etiqueta="fogo")
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk})
        self.assertContains(resposta, 'id="sem-data"')
        self.assertContains(resposta, f'commandfor="dlg-sd-formacao-{formacao.pk}" command="show-modal"')
        self.assertContains(resposta, f'commandfor="dlg-sd-compromisso-{compromisso.pk}" command="show-modal"')
        self.assertContains(resposta, f'<dialog class="dialogo tenda" id="dlg-sd-formacao-{formacao.pk}"')
        self.assertContains(resposta, f'action="{reverse("cronograma:editar_formacao", args=[formacao.pk])}"')
        self.assertContains(resposta, f'action="{reverse("cronograma:editar_compromisso", args=[compromisso.pk])}"')
        # Campos já preenchidos, com ids próprios para não repetir entre os diálogos.
        self.assertContains(resposta, f'value="Oração" placeholder="Encontro sem tema da apostila (ex.: Oração, Dinâmica)" maxlength="200" id="sd-f{formacao.pk}-descricao"')
        self.assertContains(resposta, f'value="Chácara" maxlength="200" id="sd-c{compromisso.pk}-local"')

    def test_dialogo_salva_e_volta_para_o_cronograma(self):
        compromisso = Compromisso.objects.create(descricao="Retiro", etiqueta="fogo")
        aqui = f"{URL}?ciclo={self.ciclo.pk}"
        resposta = self.client.post(
            reverse("cronograma:editar_compromisso", args=[compromisso.pk]),
            {"descricao": "Retiro", "inicio": "2027-03-05", "fim": "2027-03-07", "etiqueta": "fogo", "next": aqui},
        )
        self.assertRedirects(resposta, aqui, fetch_redirect_response=False)
        self.assertNotContains(self.client.get(aqui), 'id="sem-data"')

    def test_quadro_aparece_mesmo_sem_turma_escolhida(self):
        Formacao.objects.create(data=None, descricao="Oração")
        self.ciclo.delete()
        self.assertContains(self.client.get(URL), 'id="sem-data"')

    def test_sem_pendencias_nao_mostra_o_quadro(self):
        Formacao.objects.create(data=date(2027, 3, 6))
        self.assertNotContains(self.client.get(URL, {"ciclo": self.ciclo.pk}), 'id="sem-data"')

    def test_agendar_data_tira_do_quadro(self):
        formacao = Formacao.objects.create(data=None, descricao="Oração")
        url = reverse("cronograma:editar_formacao", args=[formacao.pk])
        self.client.post(url, {"data": "2027-03-06", "tema_id": "", "descricao": "Oração"})
        self.assertNotContains(self.client.get(URL, {"ciclo": self.ciclo.pk}), 'id="sem-data"')

    def test_tirar_a_data_na_edicao_avisa_e_vai_para_o_quadro(self):
        formacao = Formacao.objects.create(data=date(2027, 3, 6), descricao="Oração")
        url = reverse("cronograma:editar_formacao", args=[formacao.pk])
        resposta = self.client.post(url, {"data": "", "tema_id": "", "descricao": "Oração"})
        self.assertRedirects(resposta, f"{URL}#sem-data", fetch_redirect_response=False)
        self.assertContains(self.client.get(URL), "Formação sem data alterada.")

    def test_lote_recusa_realizar_formacao_sem_data(self):
        formacao = Formacao.objects.create(data=None)
        resposta = self.client.post(
            reverse("cronograma:alterar_situacao_em_lote"), {"ids": [formacao.pk], "situacao": "realizada"}, follow=True
        )
        self.assertContains(resposta, "Só formação prevista pode ficar sem data.")
        formacao.refresh_from_db()
        self.assertEqual(formacao.situacao, Formacao.Situacao.PREVISTA)

    def test_editar_e_excluir_formacao_sem_data(self):
        formacao = Formacao.objects.create(data=None, descricao="Oração")
        self.assertContains(self.client.get(reverse("cronograma:editar_formacao", args=[formacao.pk])), "sem data")
        resposta = self.client.post(reverse("cronograma:excluir_formacao", args=[formacao.pk]), follow=True)
        self.assertContains(resposta, "Formação sem data excluída.")
        self.assertFalse(Formacao.objects.exists())

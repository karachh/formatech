from datetime import date, time

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from acesso.models import Usuario
from cadastros.models import Ciclo
from cadastros.tests.test_tela_ciclos import ComoCoordenador
from cronograma import services
from cronograma.models import Compromisso, Formacao

URL = reverse("cronograma:cronograma")


class ComTurma:
    def setUp(self):
        super().setUp()
        self.ciclo = Ciclo.objects.create(nome="Perseverança 2027", inicio=date(2027, 2, 1), fim=date(2027, 12, 15))

    def compromisso(self, inicio=None, **campos):
        campos.setdefault("descricao", "Cenáculo")
        campos.setdefault("etiqueta", Compromisso.Etiqueta.RCC)
        return Compromisso.objects.create(inicio=inicio, **campos)


class ModeloCompromissoTests(ComTurma, TestCase):
    def test_banco_recusa_etiqueta_invalida(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.compromisso(etiqueta="amarelo")

    def test_banco_recusa_descricao_vazia(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.compromisso(descricao="")

    def test_str_sem_data(self):
        self.assertEqual(str(self.compromisso()), "Sem data · Cenáculo")

    def test_banco_recusa_fim_antes_do_inicio(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.compromisso(date(2027, 3, 10), fim=date(2027, 3, 9))

    def test_banco_recusa_fim_sem_inicio(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.compromisso(fim=date(2027, 3, 9))

    def test_quando_mostra_o_periodo(self):
        self.assertEqual(self.compromisso(date(2027, 3, 10), fim=date(2027, 3, 12)).quando, "de 10/03/2027 a 12/03/2027")
        self.assertEqual(self.compromisso(date(2027, 3, 10)).quando, "de 10/03/2027")


class ServicoCompromissoTests(ComTurma, TestCase):
    def test_agenda_com_todos_os_campos_e_limpa_espacos(self):
        compromisso = services.agendar_compromisso(
            descricao="  Corpus Christi ", inicio=date(2027, 5, 27), fim=None, horario=None, local=" Matriz ", etiqueta="civil"
        )
        compromisso.refresh_from_db()
        self.assertEqual(compromisso.descricao, "Corpus Christi")
        self.assertEqual(compromisso.local, "Matriz")
        self.assertEqual(compromisso.etiqueta, "civil")

    def test_agenda_sem_data_mesmo_fora_de_turma(self):
        compromisso = services.agendar_compromisso("Retiro", None, None, None, "", "fogo")
        self.assertIsNone(compromisso.inicio)

    def test_agenda_com_data_fora_de_turma(self):
        # Feriado pode cair nas férias: compromisso não depende de turma.
        compromisso = services.agendar_compromisso("Natal", date(2027, 12, 25), None, None, "", "civil")
        self.assertEqual(compromisso.inicio, date(2027, 12, 25))

    def test_agenda_periodo(self):
        compromisso = services.agendar_compromisso("Retiro", date(2027, 3, 5), date(2027, 3, 7), None, "", "fogo")
        compromisso.refresh_from_db()
        self.assertEqual((compromisso.inicio, compromisso.fim), (date(2027, 3, 5), date(2027, 3, 7)))

    def test_fim_igual_ao_inicio_vira_um_dia(self):
        compromisso = services.agendar_compromisso("Missa", date(2027, 3, 5), date(2027, 3, 5), None, "", "paroquia")
        self.assertIsNone(compromisso.fim)

    def test_recusa_fim_antes_do_inicio(self):
        with self.assertRaises(ValidationError) as erro:
            services.agendar_compromisso("Retiro", date(2027, 3, 7), date(2027, 3, 5), None, "", "fogo")
        self.assertIn("fim", erro.exception.message_dict)
        self.assertFalse(Compromisso.objects.exists())

    def test_recusa_fim_sem_inicio(self):
        compromisso = self.compromisso()
        with self.assertRaises(ValidationError) as erro:
            services.editar_compromisso(compromisso.pk, "Retiro", None, date(2027, 3, 5), None, "", "fogo")
        self.assertIn("inicio", erro.exception.message_dict)
        compromisso.refresh_from_db()
        self.assertEqual((compromisso.descricao, compromisso.fim), ("Cenáculo", None))

    def test_edita_e_exclui(self):
        compromisso = self.compromisso()
        services.editar_compromisso(compromisso.pk, "Missa", date(2027, 3, 1), None, time(19, 30), "Capela", "paroquia")
        compromisso.refresh_from_db()
        self.assertEqual((compromisso.descricao, compromisso.horario, compromisso.etiqueta), ("Missa", time(19, 30), "paroquia"))

        services.excluir_compromisso(compromisso.pk)
        self.assertFalse(Compromisso.objects.exists())

    def test_inexistente_propaga_does_not_exist(self):
        with self.assertRaises(Compromisso.DoesNotExist):
            services.buscar_compromisso(999)

    def test_calendario_traz_compromissos_no_dia(self):
        compromisso = self.compromisso(date(2027, 3, 10))
        cal = services.calendario_do_mes("2027-03", date(2027, 3, 1))
        dia = next(dia for semana in cal["semanas"] for dia in semana if dia["data"] == date(2027, 3, 10))
        self.assertEqual(
            dia["compromissos"], [{"compromisso": compromisso, "comeca": True, "termina": True, "titulo": True}]
        )
        self.assertEqual(cal["compromissos"], [compromisso])

    def trechos(self, cal):
        return {
            dia["data"]: (t["comeca"], t["termina"], t["titulo"])
            for semana in cal["semanas"]
            for dia in semana
            for t in dia["compromissos"]
        }

    def test_periodo_vira_faixa_que_repete_o_titulo_no_domingo(self):
        # Sexta 05/03/2027 a terça 09/03/2027: quebra de linha no domingo, 07/03.
        self.compromisso(date(2027, 3, 5), fim=date(2027, 3, 9))
        trechos = self.trechos(services.calendario_do_mes("2027-03", date(2027, 3, 1)))
        self.assertEqual(
            trechos,
            {
                date(2027, 3, 5): (True, False, True),
                date(2027, 3, 6): (False, False, False),
                date(2027, 3, 7): (False, False, True),
                date(2027, 3, 8): (False, False, False),
                date(2027, 3, 9): (False, True, False),
            },
        )

    def test_periodo_que_vem_do_mes_anterior_aparece_com_titulo(self):
        # Calendário de abril/2027 começa no domingo 28/03; o retiro começou antes da janela.
        self.compromisso(date(2027, 3, 20), fim=date(2027, 3, 30))
        trechos = self.trechos(services.calendario_do_mes("2027-04", date(2027, 4, 1)))
        self.assertEqual(sorted(trechos), [date(2027, 3, 28), date(2027, 3, 29), date(2027, 3, 30)])
        self.assertEqual(trechos[date(2027, 3, 28)], (False, False, True))

    def test_periodo_que_passa_da_janela_para_no_ultimo_dia_do_calendario(self):
        # Março/2027 vai até o sábado 10/04 na grade; o período segue até 20/04.
        self.compromisso(date(2027, 4, 8), fim=date(2027, 4, 20))
        trechos = self.trechos(services.calendario_do_mes("2027-03", date(2027, 3, 1)))
        self.assertEqual(sorted(trechos), [date(2027, 4, 8), date(2027, 4, 9), date(2027, 4, 10)])
        self.assertEqual(trechos[date(2027, 4, 10)], (False, False, False))

    def test_mais_longo_vem_antes_entre_os_que_comecam_no_mesmo_dia(self):
        curto = self.compromisso(date(2027, 3, 5), fim=date(2027, 3, 7), descricao="Curto")
        longo = self.compromisso(date(2027, 3, 5), fim=date(2027, 3, 9), descricao="Longo")
        cal = services.calendario_do_mes("2027-03", date(2027, 3, 1))
        dia = next(dia for semana in cal["semanas"] for dia in semana if dia["data"] == date(2027, 3, 5))
        self.assertEqual([t["compromisso"] for t in dia["compromissos"]], [longo, curto])

    def test_varios_dias_vem_antes_no_dia(self):
        curto = self.compromisso(date(2027, 3, 6), descricao="Missa")
        longo = self.compromisso(date(2027, 3, 5), fim=date(2027, 3, 7), descricao="Retiro")
        cal = services.calendario_do_mes("2027-03", date(2027, 3, 1))
        dia = next(dia for semana in cal["semanas"] for dia in semana if dia["data"] == date(2027, 3, 6))
        self.assertEqual([t["compromisso"] for t in dia["compromissos"]], [longo, curto])

    def test_itens_da_lista_juntam_por_data_so_dentro_da_turma(self):
        depois = Formacao.objects.create(data=date(2027, 3, 20))
        antes = self.compromisso(date(2027, 3, 10))
        self.compromisso(date(2027, 12, 25))  # fora da turma
        self.compromisso()  # sem data
        self.assertEqual(services.itens_da_lista(self.ciclo), [antes, depois])

    def test_lista_inclui_periodo_que_cruza_o_inicio_da_turma(self):
        cruza = self.compromisso(date(2027, 1, 28), fim=date(2027, 2, 2))
        self.compromisso(date(2027, 1, 20), fim=date(2027, 1, 31))  # termina antes da turma
        self.assertEqual(services.itens_da_lista(self.ciclo), [cruza])

    def test_lista_inclui_periodo_que_cobre_a_turma_inteira(self):
        cobre = self.compromisso(date(2027, 1, 1), fim=date(2027, 12, 31))
        self.assertEqual(services.itens_da_lista(self.ciclo), [cobre])

    def test_lista_ordena_compromissos_do_mesmo_dia_pelo_horario(self):
        noite = self.compromisso(date(2027, 3, 5), fim=date(2027, 3, 6), horario=time(19, 0))
        manha = self.compromisso(date(2027, 3, 5), horario=time(8, 0))
        self.assertEqual(services.itens_da_lista(self.ciclo), [manha, noite])

    def test_pendentes_sem_data_juntam_formacoes_e_compromissos(self):
        formacao = Formacao.objects.create(data=None, descricao="Oração")
        compromisso = self.compromisso()
        Formacao.objects.create(data=date(2027, 3, 6))
        self.compromisso(date(2027, 3, 6))
        self.assertEqual(services.pendentes_sem_data(), [formacao, compromisso])


class TelaCompromissoTests(ComoCoordenador, ComTurma, TestCase):
    def postar_outro(self, **campos):
        dados = {"tipo": "compromisso", "outro-descricao": "Cenáculo", "outro-etiqueta": "rcc"}
        dados.update({f"outro-{chave}": valor for chave, valor in campos.items()})
        return self.client.post(URL, dados)

    def test_botao_agendar_abre_menu_com_formacao_e_outro(self):
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk})
        self.assertContains(resposta, 'popovertarget="menu-agendar"')
        self.assertContains(resposta, 'commandfor="dlg-agendar"')
        self.assertContains(resposta, 'commandfor="dlg-outro"')
        self.assertContains(resposta, '<kbd>N</kbd></span>Agendar</button>')
        self.assertNotContains(resposta, "RCC, Fogo, Paróquia, Civil")
        self.assertNotContains(resposta, "dura um dia só")

    def test_agenda_outro_com_data_e_volta_no_mes_dele(self):
        resposta = self.postar_outro(inicio="2027-05-27", horario="19:30", local="Matriz", etiqueta="paroquia")
        compromisso = Compromisso.objects.get()
        self.assertEqual((compromisso.horario, compromisso.etiqueta), (time(19, 30), "paroquia"))
        self.assertRedirects(resposta, f"{URL}?ciclo={self.ciclo.pk}&mes=2027-05#calendario", fetch_redirect_response=False)

    def test_agenda_outro_com_data_fora_de_turma_volta_sem_turma(self):
        resposta = self.postar_outro(inicio="2028-01-01", etiqueta="civil")
        self.assertRedirects(resposta, f"{URL}?mes=2028-01#calendario", fetch_redirect_response=False)

    def test_agenda_outro_sem_data_vai_para_o_quadro(self):
        resposta = self.postar_outro()
        self.assertIsNone(Compromisso.objects.get().inicio)
        self.assertRedirects(resposta, f"{URL}#sem-data", fetch_redirect_response=False)

    def test_outro_sem_etiqueta_reabre_o_dialogo_com_erro(self):
        resposta = self.client.post(URL, {"tipo": "compromisso", "outro-descricao": "Cenáculo"})
        self.assertEqual(resposta.status_code, 200)
        self.assertTrue(resposta.context["abrir_outro"])
        self.assertFalse(resposta.context["abrir_agendar"])
        self.assertFalse(Compromisso.objects.exists())

    def test_agenda_outro_com_periodo_invalido_mostra_erro(self):
        resposta = self.postar_outro(inicio="2027-05-27", fim="2027-05-20")
        self.assertEqual(resposta.status_code, 200)
        self.assertTrue(resposta.context["abrir_outro"])
        self.assertContains(resposta, "A data final não pode ser antes da inicial.")
        self.assertFalse(Compromisso.objects.exists())

    def test_post_de_outro_nao_valida_o_form_da_formacao(self):
        self.postar_outro()
        self.assertFalse(Formacao.objects.exists())

    def test_calendario_mostra_compromisso_com_cor_e_cartao(self):
        compromisso = self.compromisso(date(2027, 3, 10), etiqueta="fogo")
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "mes": "2027-03"})
        self.assertContains(resposta, 'class="cal-evento compromisso fogo"')
        self.assertContains(resposta, f'id="compromisso-{compromisso.pk}"')
        self.assertContains(resposta, reverse("cronograma:editar_compromisso", args=[compromisso.pk]))

    def test_calendario_emenda_os_trechos_do_periodo(self):
        self.compromisso(date(2027, 3, 5), fim=date(2027, 3, 9), descricao="Retiro", etiqueta="fogo")
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "mes": "2027-03"})
        self.assertContains(resposta, "compromisso fogo continua-depois", count=1)
        self.assertContains(resposta, "compromisso fogo continua-antes continua-depois", count=3)
        self.assertContains(resposta, "compromisso fogo continua-antes\"", count=1)
        self.assertContains(resposta, "5 de março a 9 de março")

    def test_lista_mostra_compromisso_misturado_sem_selecao(self):
        Formacao.objects.create(data=date(2027, 3, 20))
        self.compromisso(date(2027, 3, 10), horario=time(19, 30), etiqueta="civil", local="Matriz")
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "visao": "lista"})
        self.assertContains(resposta, 'class="linha-compromisso civil"')
        self.assertContains(resposta, "10/03/2027 · 19:30")
        self.assertContains(resposta, "· Matriz")
        self.assertContains(resposta, 'name="ids"', count=1)  # só a formação entra no lote
        self.assertLess(resposta.content.find(b"linha-compromisso"), resposta.content.find(b"data-linha>"))

    def test_etiqueta_ministerio_no_calendario_e_na_legenda(self):
        self.compromisso(date(2027, 3, 10), etiqueta="ministerio")
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "mes": "2027-03"})
        self.assertContains(resposta, "cal-evento compromisso ministerio")
        self.assertContains(resposta, '<span class="etq ministerio">Ministério</span>')
        self.assertContains(resposta, '<i class="ministerio"></i>Ministério')

    def test_lista_mostra_periodo(self):
        self.compromisso(date(2027, 3, 12), fim=date(2027, 3, 14))
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "visao": "lista"})
        self.assertContains(resposta, "12/03/2027 a 14/03/2027")

    def test_cartao_de_um_dia_mostra_dia_da_semana_e_horario(self):
        self.compromisso(date(2027, 3, 10), horario=time(19, 30))
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "mes": "2027-03"})
        self.assertContains(resposta, "Quarta-feira, 10 de março · 19:30")

    def test_formacao_continua_com_uma_data_so(self):
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk})
        formulario = resposta.content.decode().split('id="dlg-agendar"')[1].split("</dialog>")[0]
        self.assertIn('name="data"', formulario)
        self.assertNotIn("Data inicial", formulario)
        self.assertNotIn("Data final", formulario)

    def test_lista_ordena_compromisso_pela_etiqueta_na_coluna_situacao(self):
        Formacao.objects.create(data=date(2027, 3, 20))  # "Prevista"
        self.compromisso(date(2027, 3, 10), etiqueta="civil")  # "Civil"
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "visao": "lista", "ordem": "-situacao"})
        self.assertLess(resposta.content.find(b"data-linha>"), resposta.content.find(b"linha-compromisso"))
        for ordem in ("formador", "tema"):
            self.assertEqual(self.client.get(URL, {"ciclo": self.ciclo.pk, "visao": "lista", "ordem": ordem}).status_code, 200)

    def test_turma_so_com_compromisso_mostra_a_lista(self):
        self.compromisso(date(2027, 3, 10))
        resposta = self.client.get(URL, {"ciclo": self.ciclo.pk, "visao": "lista"})
        self.assertContains(resposta, "linha-compromisso")
        self.assertNotContains(resposta, "Nenhuma formação nesta turma")

    def test_edita_compromisso_e_volta_para_o_next(self):
        compromisso = self.compromisso()
        url = reverse("cronograma:editar_compromisso", args=[compromisso.pk])
        resposta = self.client.post(
            url,
            {"descricao": "Cenáculo", "inicio": "2027-04-02", "fim": "2027-04-04", "local": "", "etiqueta": "rcc", "next": f"{URL}?visao=lista"},
        )
        compromisso.refresh_from_db()
        self.assertEqual((compromisso.inicio, compromisso.fim), (date(2027, 4, 2), date(2027, 4, 4)))
        self.assertRedirects(resposta, f"{URL}?visao=lista", fetch_redirect_response=False)

    def test_edita_sem_next_volta_ao_calendario_do_mes(self):
        compromisso = self.compromisso()
        url = reverse("cronograma:editar_compromisso", args=[compromisso.pk])
        resposta = self.client.post(url, {"descricao": "Cenáculo", "inicio": "2027-04-02", "local": "", "etiqueta": "rcc"})
        self.assertRedirects(resposta, f"{URL}?ciclo={self.ciclo.pk}&mes=2027-04#calendario", fetch_redirect_response=False)

    def test_edicao_invalida_nao_grava(self):
        compromisso = self.compromisso()
        url = reverse("cronograma:editar_compromisso", args=[compromisso.pk])
        resposta = self.client.post(url, {"descricao": "Outro nome", "inicio": "2027-04-02"})
        self.assertEqual(resposta.status_code, 200)
        self.assertTrue(resposta.context["form"].errors["etiqueta"])
        compromisso.refresh_from_db()
        self.assertEqual((compromisso.descricao, compromisso.inicio), ("Cenáculo", None))

    def test_edicao_com_fim_sem_inicio_mostra_erro_e_nao_grava(self):
        compromisso = self.compromisso()
        url = reverse("cronograma:editar_compromisso", args=[compromisso.pk])
        resposta = self.client.post(url, {"descricao": "Cenáculo", "fim": "2027-04-02", "etiqueta": "rcc"})
        self.assertContains(resposta, "Informe a data inicial.")
        compromisso.refresh_from_db()
        self.assertIsNone(compromisso.fim)

    def test_editar_inexistente_e_404(self):
        self.assertEqual(self.client.get(reverse("cronograma:editar_compromisso", args=[999])).status_code, 404)

    def test_tela_de_edicao_preenche_os_campos(self):
        compromisso = self.compromisso(date(2027, 3, 10), fim=date(2027, 3, 11), horario=time(8, 0), etiqueta="fogo")
        resposta = self.client.get(reverse("cronograma:editar_compromisso", args=[compromisso.pk]))
        self.assertContains(resposta, 'value="2027-03-10"')
        self.assertContains(resposta, 'value="2027-03-11"')
        self.assertContains(resposta, "Data inicial")
        self.assertContains(resposta, "Data final")
        self.assertContains(resposta, 'value="08:00"')
        self.assertContains(resposta, 'value="fogo"')

    def test_exclui_compromisso_so_por_post(self):
        compromisso = self.compromisso()
        url = reverse("cronograma:excluir_compromisso", args=[compromisso.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        resposta = self.client.post(url, {"next": f"{URL}?visao=lista"}, follow=True)
        self.assertFalse(Compromisso.objects.exists())
        self.assertContains(resposta, "Compromisso sem data excluído.")

    def test_excluir_inexistente_e_404(self):
        self.assertEqual(self.client.post(reverse("cronograma:excluir_compromisso", args=[999])).status_code, 404)


class FormadorVeCompromissoTests(ComTurma, TestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(Usuario.objects.create_user(username="form", password="x", perfil=Usuario.Perfil.FORMADOR))

    def test_ve_no_calendario_do_inicio_sem_editar(self):
        compromisso = self.compromisso(timezone.localdate(), descricao="Feriado municipal", etiqueta="civil")
        resposta = self.client.get(reverse("acesso:home"))
        self.assertContains(resposta, "Feriado municipal")
        self.assertNotContains(resposta, reverse("cronograma:editar_compromisso", args=[compromisso.pk]))

    def test_nao_edita_nem_exclui(self):
        compromisso = self.compromisso()
        self.assertEqual(self.client.get(reverse("cronograma:editar_compromisso", args=[compromisso.pk])).status_code, 403)
        self.client.post(reverse("cronograma:excluir_compromisso", args=[compromisso.pk]))
        self.assertTrue(Compromisso.objects.exists())

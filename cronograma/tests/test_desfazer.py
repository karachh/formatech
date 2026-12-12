from datetime import date

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from acesso.models import Usuario
from cadastros.models import Ciclo, Formador
from cronograma import desfazer
from cronograma.models import Formacao, TrocaFormador


class RegrasPurasTests(SimpleTestCase):
    def test_escalacao_so_volta_se_o_formador_e_o_mesmo(self):
        dados = desfazer.dados_de_escalacao(1, 7)
        self.assertTrue(desfazer.escalacao_pode_voltar(dados, 7))
        self.assertFalse(desfazer.escalacao_pode_voltar(dados, 8))
        self.assertFalse(desfazer.escalacao_pode_voltar(dados, None))

    def test_troca_so_volta_se_o_atual_e_o_que_entrou(self):
        dados = desfazer.dados_de_troca(1, 7, 8)
        self.assertTrue(desfazer.troca_pode_voltar(dados, 8))
        self.assertFalse(desfazer.troca_pode_voltar(dados, 9))
        self.assertFalse(desfazer.troca_pode_voltar(dados, 7))

    def test_situacoes_so_das_que_continuam_como_a_acao_deixou(self):
        dados = desfazer.dados_de_situacao("realizada", {1: "prevista", 2: "cancelada", 3: "prevista"})
        atuais = {1: "realizada", 2: "prevista", 3: "realizada"}  # 2 mudou depois; 4 sumiu
        self.assertEqual(desfazer.situacoes_a_restaurar(dados, atuais), {1: "prevista", 3: "prevista"})

    def test_dados_sao_json_simples(self):
        import json
        for dados in (desfazer.dados_de_escalacao(1, 2), desfazer.dados_de_troca(1, 2, 3), desfazer.dados_de_situacao("realizada", {1: "prevista"})):
            self.assertEqual(json.loads(json.dumps(dados)), dados)

    def test_acao_desconhecida_nao_executa(self):
        with self.assertRaises(desfazer.NaoDaMaisParaDesfazer):
            desfazer.desfazer({"acao": "apagar-tudo"})


class DesfazerTelaTests(TestCase):
    def setUp(self):
        Ciclo.objects.create(nome="2027", inicio=date(2027, 1, 1), fim=date(2027, 12, 31))
        mk = lambda n: Formador.objects.create(nome=n, inicio_servico=date(2020, 1, 1), ff1=True)
        self.ana, self.bia, self.caio = mk("Ana"), mk("Bia"), mk("Caio")
        self.f = Formacao.objects.create(data=date(2027, 3, 10))
        self.c = Usuario.objects.create_user(username="c", password="x", perfil=Usuario.Perfil.COORDENADOR)
        self.client.force_login(self.c)
        self.url = reverse("cronograma:desfazer")

    def token(self):
        return self.client.session["desfazer"][-1]["token"]

    def desfazer(self, token=None):
        return self.client.post(self.url, {"token": token or self.token()}, follow=True)

    def escalar(self, formador):
        self.client.post(reverse("cronograma:escalar_formador", args=[self.f.pk]), {"formador_id": formador.pk})

    def trocar(self, formador):
        self.client.post(reverse("cronograma:trocar_formador", args=[self.f.pk]), {"formador_id": formador.pk})

    def mensagens(self, resposta):
        return [str(m) for m in resposta.context["messages"]]

    # escalar
    def test_desfaz_escalacao(self):
        self.escalar(self.ana)
        self.desfazer()
        self.f.refresh_from_db()
        self.assertIsNone(self.f.formador)

    def test_escalacao_alterada_no_meio_do_caminho(self):
        self.escalar(self.ana)
        token = self.token()
        self.trocar(self.bia)
        resposta = self.desfazer(token)
        self.assertIn("Não dá mais para desfazer: a formação foi alterada.", self.mensagens(resposta))
        self.f.refresh_from_db()
        self.assertEqual(self.f.formador, self.bia)

    # trocar
    def test_desfaz_troca_com_nova_troca_e_sem_apagar_a_anterior(self):
        self.f.formador = self.ana
        self.f.save()
        self.trocar(self.bia)
        primeira = TrocaFormador.objects.get()
        self.desfazer()
        self.f.refresh_from_db()
        self.assertEqual(self.f.formador, self.ana)
        trocas = list(TrocaFormador.objects.order_by("pk"))
        self.assertEqual(len(trocas), 2)
        self.assertEqual(trocas[0].pk, primeira.pk)
        self.assertEqual((trocas[1].formador_anterior, trocas[1].formador_novo), (self.bia, self.ana))

    def test_troca_alterada_no_meio_do_caminho(self):
        self.f.formador = self.ana
        self.f.save()
        self.trocar(self.bia)
        token = self.token()
        self.trocar(self.caio)
        resposta = self.desfazer(token)
        self.assertIn("Não dá mais para desfazer: a formação foi alterada.", self.mensagens(resposta))
        self.f.refresh_from_db()
        self.assertEqual(self.f.formador, self.caio)
        self.assertEqual(TrocaFormador.objects.count(), 2)

    def test_troca_com_formador_anterior_inativo(self):
        self.f.formador = self.ana
        self.f.save()
        self.trocar(self.bia)
        Formador.objects.filter(pk=self.ana.pk).update(ativo=False)
        resposta = self.desfazer()
        self.assertTrue(any("inativo" in m for m in self.mensagens(resposta)))
        self.f.refresh_from_db()
        self.assertEqual(self.f.formador, self.bia)

    # situação em lote
    def lote(self, ids, situacao):
        self.client.post(reverse("cronograma:alterar_situacao_em_lote"), {"ids": ids, "situacao": situacao})

    def test_desfaz_situacao_em_lote(self):
        g = Formacao.objects.create(data=date(2027, 3, 17), situacao="cancelada")
        self.lote([self.f.pk, g.pk], "realizada")
        self.desfazer()
        self.f.refresh_from_db(); g.refresh_from_db()
        self.assertEqual((self.f.situacao, g.situacao), ("prevista", "cancelada"))

    def test_lote_restaura_so_as_que_continuam_como_a_acao_deixou(self):
        g = Formacao.objects.create(data=date(2027, 3, 17))
        self.lote([self.f.pk, g.pk], "realizada")
        token = self.token()
        Formacao.objects.filter(pk=g.pk).update(situacao="cancelada")
        resposta = self.desfazer(token)
        self.f.refresh_from_db(); g.refresh_from_db()
        self.assertEqual((self.f.situacao, g.situacao), ("prevista", "cancelada"))
        self.assertTrue(any("foi alterada" in m for m in self.mensagens(resposta)))

    def test_lote_com_todas_alteradas_nao_faz_nada(self):
        self.lote([self.f.pk], "realizada")
        token = self.token()
        Formacao.objects.filter(pk=self.f.pk).update(situacao="cancelada")
        resposta = self.desfazer(token)
        self.assertIn("Não dá mais para desfazer: a formação foi alterada.", self.mensagens(resposta))
        self.f.refresh_from_db()
        self.assertEqual(self.f.situacao, "cancelada")

    # token e permissão
    def test_token_so_vale_uma_vez(self):
        self.escalar(self.ana)
        token = self.token()
        self.desfazer(token)
        self.escalar(self.bia)
        resposta = self.desfazer(token)
        self.assertIn("Não dá mais para desfazer.", self.mensagens(resposta))
        self.f.refresh_from_db()
        self.assertEqual(self.f.formador, self.bia)

    def test_token_invalido_ou_vazio(self):
        self.escalar(self.ana)
        for token in ("nao-existe", ""):
            resposta = self.client.post(self.url, {"token": token}, follow=True)
            self.assertIn("Não dá mais para desfazer.", self.mensagens(resposta))
        self.f.refresh_from_db()
        self.assertEqual(self.f.formador, self.ana)

    def test_formador_recebe_403_e_nada_muda(self):
        self.escalar(self.ana)
        token = self.token()
        u = Usuario.objects.create_user(username="f", password="x", perfil=Usuario.Perfil.FORMADOR)
        self.client.force_login(u)
        self.assertEqual(self.client.post(self.url, {"token": token}).status_code, 403)
        self.f.refresh_from_db()
        self.assertEqual(self.f.formador, self.ana)

    def test_so_aceita_post(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_anonimo_vai_para_o_login(self):
        self.client.logout()
        self.assertEqual(self.client.post(self.url, {"token": "x"}).status_code, 302)

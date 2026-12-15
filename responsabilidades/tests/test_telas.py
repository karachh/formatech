"""A tela de responsabilidades: permissão, perseverantes (select, lote, arrastar, desfazer), frentes e filtros.

RN010: avisos nunca bloqueiam. NFR001: a gravação em lote é um serviço só (tudo ou nada). RN007: trocar
de responsável fecha um acompanhamento e abre outro; o desfazer aplica o `anteriores`."""
from datetime import timedelta
from unittest import mock

from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from acesso.models import Usuario
from cadastros import services as cadastros
from cadastros.models import Ciclo, Formador, Perseverante
from core import desfazer
from responsabilidades import services
from responsabilidades.models import Frente
from responsabilidades.tests.base import ComTurma

SENHA = "Retiro-de-Carnaval-2027"
HOJE = timezone.localdate()


def mensagens(resposta):
    return [str(m) for m in get_messages(resposta.wsgi_request)]


class TelaBase(ComTurma, TestCase):
    def setUp(self):
        super().setUp()
        self.coordenador = Usuario.objects.create_user("coord", password=SENHA, perfil=Usuario.Perfil.COORDENADOR)
        self.usuario_formador = Usuario.objects.create_user("form", password=SENHA, perfil=Usuario.Perfil.FORMADOR)
        self.client.force_login(self.coordenador)
        self.url = reverse("responsabilidades:responsabilidades")
        self.mover = reverse("responsabilidades:mover")

    def ver(self, aba="perseverantes", **extra):
        return self.client.get(self.url, {"ciclo": self.turma.pk, "aba": aba, **extra})

    def responsavel(self, perseverante):
        return services.responsavel_do_perseverante(perseverante.pk)

    def mover_cartao(self, perseverante, destino):
        return self.client.post(
            self.mover, {"mover": perseverante.pk, f"formador_{perseverante.pk}": destino}, follow=True
        )


class PermissaoTests(TelaBase):
    def test_formador_nao_acessa_nem_grava(self):
        self.client.force_login(self.usuario_formador)
        self.assertEqual(self.ver().status_code, 403)
        self.assertEqual(self.client.post(self.mover, {"ids": [self.ana.pk], "destino": self.marina.pk}).status_code, 403)
        self.assertIsNone(self.responsavel(self.ana))

    def test_sem_login_vai_para_o_login(self):
        self.client.logout()
        resposta = self.ver()
        self.assertEqual(resposta.status_code, 302)
        self.assertIn(reverse("acesso:login"), resposta.url)

    def test_menu_do_coordenador_tem_a_tela_e_o_atalho(self):
        pagina = self.ver().content.decode()
        self.assertIn(self.url, pagina)
        self.assertIn('data-atalho-ir="r"', pagina)

    def test_menu_do_formador_nao_tem_a_tela(self):
        self.client.force_login(self.usuario_formador)
        self.assertNotIn(self.url, self.client.get(reverse("acesso:home")).content.decode())


class FiltroETelaTests(TelaBase):
    def test_quadro_com_coluna_sem_responsavel_e_carga_por_formador(self):
        services.atribuir_perseverantes(self.marina.pk, [self.ana.pk, self.bia.pk], HOJE)
        pagina = self.ver().content.decode()
        self.assertIn("Sem responsável", pagina)
        self.assertIn("1 perseverante</small>", pagina)  # Sem responsável: Caio
        self.assertIn("2 perseverantes</small>", pagina)  # Marina
        self.assertIn("0 perseverantes</small>", pagina)  # João

    def test_turma_sem_perseverantes_mostra_tela_vazia(self):
        resposta = self.client.get(self.url, {"ciclo": self.outra_turma.pk})
        self.assertContains(resposta, "Nenhum perseverante nesta turma")

    def test_sem_formadores_mostra_tela_vazia(self):
        Formador.objects.all().delete()
        self.assertContains(self.ver(), "Nenhum formador cadastrado")
        self.assertContains(self.ver("frentes"), "Nenhum formador cadastrado")

    def test_sem_frentes_mostra_tela_vazia_com_cadastro(self):
        Frente.objects.all().delete()
        self.assertContains(self.ver("frentes"), "Nenhuma frente ativa")

    def test_turma_inexistente_cai_na_turma_de_hoje_como_no_cronograma(self):
        self.assertEqual(self.client.get(self.url, {"ciclo": 99999}).status_code, 200)
        self.assertEqual(self.client.get(self.url, {"ciclo": "abc"}).status_code, 200)

    def test_aba_invalida_cai_em_perseverantes(self):
        self.assertContains(self.ver("qualquer"), 'id="coluna-nenhum"')

    def test_sem_ciclo_usa_a_turma_de_hoje(self):
        Perseverante.objects.all().delete()
        Ciclo.objects.all().delete()
        atual = Ciclo.objects.create(nome="Atual", inicio=HOJE - timedelta(days=5), fim=HOJE + timedelta(days=60))
        resposta = self.client.get(self.url)
        self.assertEqual(resposta.context["dados"]["ciclo"], atual)

    def test_sem_turma_de_hoje_pede_para_escolher(self):
        Perseverante.objects.all().delete()
        Ciclo.objects.all().delete()
        self.assertContains(self.client.get(self.url), "Escolha uma turma")


class SemAvisosTests(TelaBase):
    def test_responsabilidades_nao_mostram_avisos_nem_tudo_distribuido(self):
        pagina = self.ver().content.decode()  # as pendências ficam só no início
        self.assertNotIn("está sem responsável", pagina)
        self.assertNotIn("Tudo distribuído", pagina)
        self.assertNotIn("avisos-dist", pagina)


class PerseverantesTests(TelaBase):
    def test_atribuir_pelo_cartao(self):
        resposta = self.mover_cartao(self.ana, self.marina.pk)
        self.assertEqual(self.responsavel(self.ana), self.marina)
        self.assertIn("Ana agora com Marina.", mensagens(resposta))
        self.assertContains(resposta, "Desfazer")

    def test_remover_pelo_cartao(self):
        services.atribuir_perseverantes(self.marina.pk, [self.ana.pk], HOJE)
        resposta = self.mover_cartao(self.ana, "nenhum")
        self.assertIsNone(self.responsavel(self.ana))
        self.assertIn("Ana agora sem responsável.", mensagens(resposta))

    def test_mover_para_o_mesmo_responsavel_nao_muda_nada(self):
        services.atribuir_perseverantes(self.marina.pk, [self.ana.pk], HOJE)
        resposta = self.mover_cartao(self.ana, self.marina.pk)
        self.assertIn("Nada mudou", mensagens(resposta)[0])
        self.assertNotIn("desfazer", self.client.session)

    def test_mover_leva_so_o_cartao_mesmo_com_outros_marcados(self):
        self.client.post(self.mover, {"mover": self.ana.pk, f"formador_{self.ana.pk}": self.marina.pk, "ids": [self.bia.pk]})
        self.assertEqual(self.responsavel(self.ana), self.marina)
        self.assertIsNone(self.responsavel(self.bia))

    def test_arrastar_envia_ids_e_destino(self):
        resposta = self.client.post(self.mover, {"ids": [self.ana.pk, self.bia.pk], "destino": self.joao.pk}, follow=True)
        self.assertEqual(self.responsavel(self.ana), self.joao)
        self.assertEqual(self.responsavel(self.bia), self.joao)
        self.assertIn("Ana e Bia agora com João.", mensagens(resposta))

    def test_arrastar_para_sem_responsavel(self):
        services.atribuir_perseverantes(self.joao.pk, [self.ana.pk], HOJE)
        self.client.post(self.mover, {"ids": [self.ana.pk], "destino": "nenhum"})
        self.assertIsNone(self.responsavel(self.ana))

    def test_destino_invalido_ou_inativo_nao_grava(self):
        cadastros.inativar_formador(self.joao.pk)
        for destino in ("abc", "99999", self.joao.pk):
            with self.subTest(destino=destino):
                resposta = self.client.post(self.mover, {"ids": [self.ana.pk], "destino": destino}, follow=True)
                self.assertIsNone(self.responsavel(self.ana))
                self.assertTrue(mensagens(resposta))

    def test_sem_escolha_de_responsavel_avisa(self):
        resposta = self.client.post(self.mover, {"mover": self.ana.pk}, follow=True)
        self.assertIn("Escolha o responsável.", mensagens(resposta))

    def test_arrastar_sem_destino_avisa(self):
        resposta = self.client.post(self.mover, {"ids": [self.ana.pk]}, follow=True)
        self.assertIn("Escolha o responsável.", mensagens(resposta))
        self.assertIsNone(self.responsavel(self.ana))

    def test_ids_que_nao_sao_numero_sao_ignorados(self):
        self.client.post(self.mover, {"ids": ["x", self.ana.pk, "1.5"], "destino": self.marina.pk})
        self.assertEqual(self.responsavel(self.ana), self.marina)

    def test_sem_ids_avisa(self):
        resposta = self.client.post(self.mover, {"destino": self.marina.pk}, follow=True)
        self.assertIn("Nenhum perseverante selecionado.", mensagens(resposta))

    def test_lote_atribui_aos_marcados(self):
        url = reverse("responsabilidades:lote")
        resposta = self.client.post(
            url, {"ids": [self.ana.pk, self.bia.pk], "formador_lote": self.marina.pk, "acao": "atribuir"}, follow=True
        )
        self.assertEqual(self.responsavel(self.ana), self.marina)
        self.assertEqual(self.responsavel(self.bia), self.marina)
        self.assertIsNone(self.responsavel(self.caio))
        self.assertIn("Ana e Bia agora com Marina.", mensagens(resposta))

    def test_mensagem_com_mais_de_tres_nomes_resume(self):
        extras = [Perseverante.objects.create(nome=n, ciclo=self.turma) for n in ("Davi", "Eva")]
        ids = [self.ana.pk, self.bia.pk, self.caio.pk] + [p.pk for p in extras]
        resposta = self.client.post(
            reverse("responsabilidades:lote"), {"ids": ids, "formador_lote": self.marina.pk, "acao": "atribuir"}, follow=True
        )
        self.assertIn("Ana, Bia, Caio e mais 2 agora com Marina.", mensagens(resposta))

    def test_lote_remove_o_responsavel(self):
        services.atribuir_perseverantes(self.marina.pk, [self.ana.pk, self.bia.pk], HOJE)
        self.client.post(reverse("responsabilidades:lote"), {"ids": [self.ana.pk, self.bia.pk], "acao": "remover"})
        self.assertIsNone(self.responsavel(self.ana))
        self.assertIsNone(self.responsavel(self.bia))

    def test_lote_sem_formador_ou_sem_marcados_avisa(self):
        url = reverse("responsabilidades:lote")
        resposta = self.client.post(url, {"ids": [self.ana.pk], "acao": "atribuir"}, follow=True)
        self.assertIn("Para atribuir, escolha o formador em “Atribuir a”.", mensagens(resposta))
        resposta = self.client.post(url, {"formador_lote": self.marina.pk, "acao": "atribuir"}, follow=True)
        self.assertIn("Nenhum perseverante selecionado.", mensagens(resposta))
        self.assertIsNone(self.responsavel(self.ana))

    def test_next_de_fora_do_site_e_ignorado(self):
        resposta = self.client.post(self.mover, {"ids": [self.ana.pk], "destino": self.marina.pk, "next": "https://outro.site/"})
        self.assertEqual(resposta.url, self.url)

    def test_next_do_site_e_respeitado(self):
        destino = f"{self.url}?ciclo={self.turma.pk}&aba=perseverantes"
        resposta = self.client.post(self.mover, {"ids": [self.ana.pk], "destino": self.marina.pk, "next": destino})
        self.assertEqual(resposta.url, destino)

    def test_cartao_tem_select_botao_mover_e_caixa_de_selecao(self):
        pagina = self.ver().content.decode()
        self.assertIn(f'name="formador_{self.ana.pk}"', pagina)
        self.assertIn(f'name="mover" value="{self.ana.pk}"', pagina)
        self.assertIn(f'name="ids" value="{self.ana.pk}"', pagina)
        self.assertIn("data-arrastar", pagina)
        self.assertIn("Atribuir a</label>", pagina)
        self.assertIn("Remover responsável", pagina)

    def test_formador_inativo_com_perseverantes_aparece_sem_receber_arrasto(self):
        services.atribuir_perseverantes(self.joao.pk, [self.ana.pk], HOJE)
        cadastros.inativar_formador(self.joao.pk)
        pagina = self.ver().content.decode()
        self.assertIn("João", pagina)
        self.assertIn("(inativo)", pagina)
        self.assertNotIn(f'data-destino="{self.joao.pk}"', pagina)


class DesfazerTests(TelaBase):
    def desfazer_url(self):
        return reverse("responsabilidades:desfazer")

    def token(self):
        return self.client.session["desfazer"][-1]["token"]

    def test_desfaz_a_atribuicao(self):
        self.mover_cartao(self.ana, self.marina.pk)
        resposta = self.client.post(self.desfazer_url(), {"token": self.token()}, follow=True)
        self.assertIsNone(self.responsavel(self.ana))
        self.assertIn("Desfeito.", mensagens(resposta))

    def test_desfaz_a_troca_de_responsavel(self):
        services.atribuir_perseverantes(self.marina.pk, [self.ana.pk], HOJE)
        self.mover_cartao(self.ana, self.joao.pk)
        self.client.post(self.desfazer_url(), {"token": self.token()})
        self.assertEqual(self.responsavel(self.ana), self.marina)

    def test_uso_unico(self):
        self.mover_cartao(self.ana, self.marina.pk)
        token = self.token()
        self.client.post(self.desfazer_url(), {"token": token})
        services.atribuir_perseverantes(self.joao.pk, [self.ana.pk], HOJE)
        resposta = self.client.post(self.desfazer_url(), {"token": token}, follow=True)
        self.assertIn("Não dá mais para desfazer.", mensagens(resposta))
        self.assertEqual(self.responsavel(self.ana), self.joao)

    def test_expirado(self):
        with mock.patch("core.desfazer._agora", return_value=1000.0):
            self.mover_cartao(self.ana, self.marina.pk)
        with mock.patch("core.desfazer._agora", return_value=1000.0 + desfazer.VALIDADE):
            resposta = self.client.post(self.desfazer_url(), {"token": self.token()}, follow=True)
        self.assertIn("Não dá mais para desfazer.", mensagens(resposta))
        self.assertEqual(self.responsavel(self.ana), self.marina)

    def test_desfazer_recusado_se_a_turma_encerrou_no_meio_do_caminho(self):
        self.mover_cartao(self.ana, self.marina.pk)
        token = self.token()
        cadastros.encerrar_ciclo(self.turma.pk)
        resposta = self.client.post(self.desfazer_url(), {"token": token}, follow=True)
        self.assertIn("Turma encerrada", " ".join(mensagens(resposta)))
        self.assertEqual(self.responsavel(self.ana), self.marina)

    def test_token_invalido(self):
        resposta = self.client.post(self.desfazer_url(), {"token": "nao-existe"}, follow=True)
        self.assertIn("Não dá mais para desfazer.", mensagens(resposta))

    def test_so_aceita_post_e_so_do_coordenador(self):
        self.assertEqual(self.client.get(self.desfazer_url()).status_code, 405)
        self.client.force_login(self.usuario_formador)
        self.assertEqual(self.client.post(self.desfazer_url(), {"token": "x"}).status_code, 403)


class TurmaEncerradaTests(TelaBase):
    def setUp(self):
        super().setUp()
        services.atribuir_perseverantes(self.marina.pk, [self.ana.pk], HOJE)
        services.definir_frentes_do_formador(self.marina.pk, self.turma.pk, [self.ruah.pk])
        cadastros.encerrar_ciclo(self.turma.pk)

    def test_perseverantes_sem_formularios_e_com_a_frase(self):
        pagina = self.ver().content.decode()
        self.assertIn("Esta turma está encerrada", pagina)
        self.assertIn("Ana", pagina)
        for marca in ('name="mover"', "data-arrastar", "data-lote", 'name="ids"', "<select name=\"formador_"):
            self.assertNotIn(marca, pagina)

    def test_frentes_sem_formularios_e_sem_cadastro(self):
        pagina = self.ver("frentes").content.decode()
        self.assertIn("Esta turma está encerrada", pagina)
        for marca in ('name="frente_ids"', "dlg-frente", "Cadastrar frente", "Inativar", "Salvar"):
            self.assertNotIn(marca, pagina)
        self.assertIn("Ruah", pagina)

    def test_post_recusado(self):
        resposta = self.client.post(self.mover, {"ids": [self.bia.pk], "destino": self.marina.pk}, follow=True)
        self.assertIsNone(self.responsavel(self.bia))
        self.assertIn("Turma encerrada", " ".join(mensagens(resposta)))
        resposta = self.client.post(
            reverse("responsabilidades:salvar_frentes", args=[self.marina.pk]),
            {"ciclo": self.turma.pk, "frente_ids": [self.servos.pk]},
            follow=True,
        )
        self.assertEqual(services.frentes_do_formador(self.marina.pk, self.turma.pk), [self.ruah])
        self.assertIn("Turma encerrada", " ".join(mensagens(resposta)))


class FrentesTests(TelaBase):
    def test_gerenciar_frentes_comeca_recolhido_e_abre_ao_editar(self):
        url = reverse("responsabilidades:responsabilidades")
        fechado = self.client.get(url, {"ciclo": self.turma.pk, "aba": "frentes"}).content.decode()
        self.assertIn('<details class="gerenciar-frentes">', fechado)
        aberto = self.client.get(url, {"ciclo": self.turma.pk, "aba": "frentes", "editar": self.ruah.pk})
        self.assertContains(aberto, '<details class="gerenciar-frentes" open>')

    def test_tabela_com_formadores_nas_linhas_e_frentes_nas_colunas(self):
        services.definir_frentes_do_formador(self.marina.pk, self.turma.pk, [self.ruah.pk])
        pagina = self.ver("frentes").content.decode()
        self.assertIn(f'form="f-frentes-{self.marina.pk}" name="frente_ids" value="{self.ruah.pk}" checked', pagina)
        self.assertIn(f'form="f-frentes-{self.marina.pk}" name="frente_ids" value="{self.servos.pk}"', pagina)
        self.assertNotIn("líder", pagina.lower())

    def test_salvar_grava_o_conjunto_da_linha(self):
        services.definir_frentes_do_formador(self.marina.pk, self.turma.pk, [self.ruah.pk])
        resposta = self.client.post(
            reverse("responsabilidades:salvar_frentes", args=[self.marina.pk]),
            {"ciclo": self.turma.pk, "frente_ids": [self.servos.pk]},
            follow=True,
        )
        self.assertEqual(services.frentes_do_formador(self.marina.pk, self.turma.pk), [self.servos])
        self.assertIn("Frentes de Marina salvas (1).", mensagens(resposta))

    def test_frente_sem_ninguem_fica_destacada_e_no_resumo(self):
        services.definir_frentes_do_formador(self.marina.pk, self.turma.pk, [self.ruah.pk])
        pagina = self.ver("frentes").content.decode()
        self.assertIn("Frentes sem responsável: <strong>Formação de servos</strong>", pagina)
        self.assertIn('class="c-item sem-responsavel"', pagina)
        # Com alguém em cada frente, o destaque some e o resumo diz que está completo.
        services.definir_frentes_do_formador(self.marina.pk, self.turma.pk, [self.ruah.pk, self.servos.pk])
        pagina = self.ver("frentes").content.decode()
        self.assertNotIn("sem-responsavel", pagina)
        self.assertIn("Toda frente tem pelo menos um formador.", pagina)

    def test_caixa_salva_sozinha_e_responde_json(self):
        url = reverse("responsabilidades:salvar_frentes", args=[self.marina.pk])
        dados = {"ciclo": self.turma.pk, "frente_ids": [self.ruah.pk]}
        resposta = self.client.post(url, dados, headers={"X-Autosalvar": "1"})
        self.assertEqual(resposta.json(), {"ok": True, "erro": None})
        self.assertEqual(services.frentes_do_formador(self.marina.pk, self.turma.pk), [self.ruah])
        # Com JS o "Salvar" some; o form da linha é marcado para salvar sozinho.
        pagina = self.ver("frentes").content.decode()
        self.assertIn(f'data-autosalvar-status="f-frentes-{self.marina.pk}"', pagina)

    def test_caixa_recusada_devolve_o_erro_em_json(self):
        services.inativar_frente(self.servos.pk)
        resposta = self.client.post(
            reverse("responsabilidades:salvar_frentes", args=[self.marina.pk]),
            {"ciclo": self.turma.pk, "frente_ids": [self.servos.pk]},
            headers={"X-Autosalvar": "1"},
        )
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("frentes ativas", resposta.json()["erro"])

    def test_salvar_sem_nenhuma_marcada_limpa_a_linha(self):
        services.definir_frentes_do_formador(self.marina.pk, self.turma.pk, [self.ruah.pk])
        self.client.post(reverse("responsabilidades:salvar_frentes", args=[self.marina.pk]), {"ciclo": self.turma.pk})
        self.assertEqual(services.frentes_do_formador(self.marina.pk, self.turma.pk), [])

    def test_salvar_com_frente_inativa_recusa_e_nao_muda_nada(self):
        services.definir_frentes_do_formador(self.marina.pk, self.turma.pk, [self.ruah.pk])
        services.inativar_frente(self.servos.pk)
        resposta = self.client.post(
            reverse("responsabilidades:salvar_frentes", args=[self.marina.pk]),
            {"ciclo": self.turma.pk, "frente_ids": [self.servos.pk]},
            follow=True,
        )
        self.assertEqual(services.frentes_do_formador(self.marina.pk, self.turma.pk), [self.ruah])
        self.assertIn("frentes ativas", " ".join(mensagens(resposta)))

    def test_salvar_com_turma_invalida_recusa(self):
        resposta = self.client.post(
            reverse("responsabilidades:salvar_frentes", args=[self.marina.pk]),
            {"ciclo": "99999", "frente_ids": [self.ruah.pk]},
            follow=True,
        )
        self.assertIn("turma válida", " ".join(mensagens(resposta)))

    def test_cadastrar_frente(self):
        resposta = self.client.post(
            reverse("responsabilidades:cadastrar_frente"),
            {"nome": "Música", "descricao": "Louvor", "ciclo": self.turma.pk},
            follow=True,
        )
        self.assertTrue(Frente.objects.filter(nome="Música", descricao="Louvor").exists())
        self.assertIn("Frente “Música” cadastrada.", mensagens(resposta))

    def test_cadastrar_frente_volta_para_a_aba_da_turma(self):
        resposta = self.client.post(
            reverse("responsabilidades:cadastrar_frente"), {"nome": "Música", "ciclo": self.turma.pk}
        )
        self.assertEqual(resposta.url, f"{self.url}?ciclo={self.turma.pk}&aba=frentes")

    def test_cadastrar_frente_repetida_reabre_o_dialogo_com_o_erro(self):
        resposta = self.client.post(
            reverse("responsabilidades:cadastrar_frente"),
            {"nome": "ruah", "ciclo": self.turma.pk},
            QUERY_STRING=f"ciclo={self.turma.pk}&aba=frentes",
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "data-aberto")
        self.assertEqual(Frente.objects.filter(nome__iexact="ruah").count(), 1)

    def test_cadastrar_frente_sem_nome_reabre_o_dialogo(self):
        resposta = self.client.post(
            reverse("responsabilidades:cadastrar_frente"), {"nome": "", "ciclo": self.turma.pk},
            QUERY_STRING=f"ciclo={self.turma.pk}&aba=frentes",
        )
        self.assertContains(resposta, "data-aberto")

    def test_cadastrar_frente_por_get_volta_para_a_aba(self):
        resposta = self.client.get(reverse("responsabilidades:cadastrar_frente"), {"ciclo": self.turma.pk})
        self.assertEqual(resposta.status_code, 302)
        self.assertIn("aba=frentes", resposta.url)

    def test_editar_frente(self):
        resposta = self.client.post(
            reverse("responsabilidades:editar_frente", args=[self.ruah.pk]),
            {"nome": "Ruah jovem", "descricao": "Jovens", "ciclo": self.turma.pk},
            follow=True,
        )
        self.ruah.refresh_from_db()
        self.assertEqual((self.ruah.nome, self.ruah.descricao), ("Ruah jovem", "Jovens"))
        self.assertIn("Frente “Ruah jovem” alterada.", mensagens(resposta))

    def test_editar_frente_com_nome_repetido_ou_vazio_nao_grava(self):
        url = reverse("responsabilidades:editar_frente", args=[self.ruah.pk])
        for nome in ("Formação de servos", ""):
            with self.subTest(nome=nome):
                resposta = self.client.post(url, {"nome": nome, "ciclo": self.turma.pk}, follow=True)
                self.ruah.refresh_from_db()
                self.assertEqual(self.ruah.nome, "Ruah")
                self.assertTrue(mensagens(resposta))

    def test_editar_frente_inexistente_e_404(self):
        self.assertEqual(self.client.post(reverse("responsabilidades:editar_frente", args=[99999]), {"nome": "X"}).status_code, 404)

    def test_link_editar_abre_a_linha_sem_js(self):
        pagina = self.ver("frentes", editar=self.ruah.pk).content.decode()
        self.assertEqual(pagina.count("data-linha-form data-aberto"), 1)

    def test_inativar_e_reativar(self):
        self.client.post(reverse("responsabilidades:inativar_frente", args=[self.ruah.pk]), {"ciclo": self.turma.pk})
        self.ruah.refresh_from_db()
        self.assertFalse(self.ruah.ativa)
        pagina = self.ver("frentes").content.decode()
        self.assertIn("Reativar", pagina)
        resposta = self.client.post(
            reverse("responsabilidades:reativar_frente", args=[self.ruah.pk]), {"ciclo": self.turma.pk}, follow=True
        )
        self.ruah.refresh_from_db()
        self.assertTrue(self.ruah.ativa)
        self.assertIn("Frente “Ruah” reativada.", mensagens(resposta))

    def test_inativar_duas_vezes_avisa(self):
        url = reverse("responsabilidades:inativar_frente", args=[self.ruah.pk])
        self.client.post(url)
        resposta = self.client.post(url, follow=True)
        self.assertIn("já está inativa", " ".join(mensagens(resposta)))

    def test_reativar_frente_ja_ativa_avisa_e_inexistente_e_404(self):
        resposta = self.client.post(reverse("responsabilidades:reativar_frente", args=[self.ruah.pk]), follow=True)
        self.assertIn("já está ativa", " ".join(mensagens(resposta)))
        self.assertEqual(self.client.post(reverse("responsabilidades:reativar_frente", args=[99999])).status_code, 404)

    def test_editar_com_valor_que_nao_e_numero_nao_abre_linha(self):
        pagina = self.ver("frentes", editar="abc")
        self.assertEqual(pagina.status_code, 200)
        self.assertNotIn("data-linha-form data-aberto", pagina.content.decode())

    def test_inativar_frente_inexistente_e_404(self):
        self.assertEqual(self.client.post(reverse("responsabilidades:inativar_frente", args=[99999])).status_code, 404)

    def test_coluna_com_a_contagem_de_formadores_por_frente(self):
        services.definir_frentes_do_formador(self.marina.pk, self.turma.pk, [self.ruah.pk])
        services.definir_frentes_do_formador(self.joao.pk, self.turma.pk, [self.ruah.pk])
        contagem = {item["frente"].pk: item["formadores"] for item in self.ver("frentes").context["lista_frentes"]}
        self.assertEqual(contagem, {self.ruah.pk: 2, self.servos.pk: 0})

    def test_frente_inativa_nao_vira_coluna_e_nao_tem_contagem(self):
        services.inativar_frente(self.servos.pk)
        resposta = self.ver("frentes")
        self.assertEqual([i["frente"] for i in resposta.context["dados"]["frentes"]], [self.ruah])
        inativa = next(i for i in resposta.context["lista_frentes"] if i["frente"] == self.servos)
        self.assertIsNone(inativa["formadores"])

    def test_formador_nao_grava_frentes(self):
        self.client.force_login(self.usuario_formador)
        for nome, args in [
            ("salvar_frentes", [self.marina.pk]),
            ("cadastrar_frente", []),
            ("editar_frente", [self.ruah.pk]),
            ("inativar_frente", [self.ruah.pk]),
            ("reativar_frente", [self.ruah.pk]),
        ]:
            with self.subTest(nome=nome):
                self.assertEqual(self.client.post(reverse(f"responsabilidades:{nome}", args=args), {"nome": "X"}).status_code, 403)

"""Frentes e responsável nas telas de cadastros (RN010: aviso, nunca bloqueio; NFC002)."""
from datetime import timedelta

from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.db import connection
from django.urls import reverse
from django.utils import timezone

from acesso.models import Usuario
from cadastros.models import Ciclo, Formador, Perseverante
from cadastros.tests.test_tela_ciclos import ComoCoordenador
from responsabilidades import services as resp
from responsabilidades.models import Acompanhamento, Frente

HOJE = timezone.localdate()


class ComTurmaDeHoje:
    def setUp(self):
        super().setUp()
        self.turma = Ciclo.objects.create(nome="Turma atual", inicio=HOJE - timedelta(days=60), fim=HOJE + timedelta(days=200))
        self.marina = Formador.objects.create(nome="Marina", inicio_servico=HOJE - timedelta(days=900))
        self.joao = Formador.objects.create(nome="João", inicio_servico=HOJE - timedelta(days=800))
        self.ana = Perseverante.objects.create(nome="Ana", ciclo=self.turma)
        self.bia = Perseverante.objects.create(nome="Bia", ciclo=self.turma)
        self.caio = Perseverante.objects.create(nome="Caio", ciclo=self.turma)
        self.frentes = [Frente.objects.create(nome=n) for n in ("Ruah", "Servos", "Integral", "Consagração")]

    def distribuir(self):
        resp.definir_frentes_do_formador(self.marina.pk, self.turma.pk, [f.pk for f in self.frentes])
        resp.atribuir_perseverantes(self.marina.pk, [self.ana.pk, self.bia.pk], HOJE)


class ListaFormadoresTests(ComTurmaDeHoje, ComoCoordenador, TestCase):
    URL = reverse("cadastros:formadores")

    def test_mostra_ate_tres_frentes_e_o_resto_como_mais_n_e_a_carga(self):
        self.distribuir()
        pagina = self.client.get(self.URL).content.decode()
        self.assertIn("Consagração", pagina)
        self.assertIn("+1", pagina)
        self.assertIn('<td class="c-num">2</td>', pagina)
        self.assertIn('<td class="c-num">0</td>', pagina)

    def test_nao_consulta_por_linha(self):
        def consultas():
            with CaptureQueriesContext(connection) as ctx:
                self.client.get(self.URL)
            return len(ctx)

        antes = consultas()
        for i in range(4):
            Formador.objects.create(nome=f"Extra {i}", inicio_servico=HOJE)
        self.assertEqual(consultas(), antes)

    def test_ordena_pela_quantidade_de_perseverantes(self):
        self.distribuir()
        pagina = self.client.get(self.URL, {"ordem": "-carga"}).content.decode()
        self.assertLess(pagina.index("Marina"), pagina.index("João"))

    def test_aviso_ao_inativar_quem_tem_perseverantes_e_nao_bloqueia(self):
        self.distribuir()
        resp.atribuir_perseverantes(self.marina.pk, [self.caio.pk], HOJE)
        pagina = self.client.get(self.URL).content.decode()
        self.assertIn("Marina acompanha 3 perseverantes; eles ficam sem responsável até você redistribuir.", pagina)
        self.assertIn("Quem acompanha perseverantes: Marina (3)", pagina)

        self.client.post(reverse("cadastros:inativar_formador", args=[self.marina.pk]))
        self.marina.refresh_from_db()
        self.assertFalse(self.marina.ativo)

    def test_sem_perseverantes_nao_tem_aviso(self):
        self.assertNotIn("ficam sem responsável", self.client.get(self.URL).content.decode())

    def test_sem_turma_em_andamento_a_lista_abre(self):
        Ciclo.objects.filter(pk=self.turma.pk).update(inicio=HOJE - timedelta(days=400), fim=HOJE - timedelta(days=100))
        resposta = self.client.get(self.URL)
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Marina")

    def test_edicao_mostra_as_frentes_so_para_leitura(self):
        self.distribuir()
        resposta = self.client.get(reverse("cadastros:editar_formador", args=[self.marina.pk]))
        self.assertContains(resposta, "Ruah")
        self.assertNotContains(resposta, 'name="frentes')


class ListaPerseverantesTests(ComTurmaDeHoje, ComoCoordenador, TestCase):
    URL = reverse("cadastros:perseverantes")

    def test_coluna_responsavel_e_filtro_sem_responsavel(self):
        self.distribuir()
        pagina = self.client.get(self.URL, {"ciclo": self.turma.pk}).content.decode()
        self.assertIn("Responsável", pagina)
        self.assertIn('<td data-rotulo="Responsável">Marina</td>', pagina)

        self.assertIn('value="sem"', pagina)
        so_sem = self.client.get(self.URL, {"ciclo": self.turma.pk, "responsavel": "sem"})
        self.assertContains(so_sem, "Caio")
        self.assertNotContains(so_sem, "Ana")

    def test_coordenador_sem_registro_de_formador_nao_tem_so_os_meus(self):
        resposta = self.client.get(self.URL, {"ciclo": self.turma.pk, "responsavel": "meus"})
        self.assertNotContains(resposta, "Só os meus")
        self.assertContains(resposta, "Ana")  # o filtro "meus" é ignorado

    def test_formador_filtra_so_os_meus_e_ve_a_tela_vazia(self):
        self.distribuir()
        usuario = Usuario.objects.create_user(username="joao", password="x", perfil=Usuario.Perfil.FORMADOR)
        self.joao.usuario = usuario
        self.joao.save()
        self.client.force_login(usuario)

        vazio = self.client.get(self.URL, {"ciclo": self.turma.pk, "responsavel": "meus"})
        self.assertContains(vazio, "Você ainda não tem perseverantes")
        self.assertContains(vazio, "Ver todos")

        resp.atribuir_perseverantes(self.joao.pk, [self.caio.pk], HOJE)
        meus = self.client.get(self.URL, {"ciclo": self.turma.pk, "responsavel": "meus"})
        self.assertContains(meus, "Caio")
        self.assertNotContains(meus, "Ana")
        self.assertNotContains(meus, 'value="sem"')

    def test_edicao_mostra_o_historico_de_acompanhamento(self):
        resp.atribuir_perseverantes(self.marina.pk, [self.ana.pk], HOJE - timedelta(days=10))
        resp.atribuir_perseverantes(self.joao.pk, [self.ana.pk], HOJE)
        pagina = self.client.get(reverse("cadastros:editar_perseverante", args=[self.ana.pk])).content.decode()
        self.assertIn("Marina", pagina)
        self.assertIn(f"a {HOJE:%d/%m/%Y}", pagina)
        self.assertIn("até agora", pagina)


class ExclusaoAPedidoTests(ComTurmaDeHoje, ComoCoordenador, TestCase):
    def test_excluir_apaga_os_acompanhamentos_e_a_lista_continua_abrindo(self):
        self.distribuir()
        resp.atribuir_perseverantes(self.joao.pk, [self.ana.pk], HOJE)  # Ana ganha histórico fechado e aberto
        self.assertEqual(Acompanhamento.objects.filter(perseverante=self.ana).count(), 2)

        resposta = self.client.post(reverse("cadastros:excluir_perseverante", args=[self.ana.pk]), follow=True)

        self.assertEqual(resposta.status_code, 200)
        self.assertFalse(Acompanhamento.objects.filter(perseverante_id=self.ana.pk).exists())
        self.assertTrue(Acompanhamento.objects.filter(perseverante=self.bia).exists())
        self.assertContains(resposta, "Perseverante excluído a pedido.")
        self.assertEqual(self.client.get(reverse("cadastros:formadores")).status_code, 200)

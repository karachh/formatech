"""Responsável e filtro "só os meus" na frequência."""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from acesso.models import Usuario
from cadastros.models import Ciclo, Formador, Perseverante
from responsabilidades import services as resp

URL = reverse("presenca:frequencia")
HOJE = timezone.localdate()


class FrequenciaResponsavelTests(TestCase):
    def setUp(self):
        self.turma = Ciclo.objects.create(nome="Atual", inicio=HOJE - timedelta(days=30), fim=HOJE + timedelta(days=200))
        self.usuario = Usuario.objects.create_user(username="marina", password="x", perfil=Usuario.Perfil.FORMADOR)
        self.marina = Formador.objects.create(nome="Marina", inicio_servico=HOJE, usuario=self.usuario)
        self.joao = Formador.objects.create(nome="João", inicio_servico=HOJE)
        self.ana = Perseverante.objects.create(nome="Ana", ciclo=self.turma)
        self.bia = Perseverante.objects.create(nome="Bia", ciclo=self.turma)
        self.caio = Perseverante.objects.create(nome="Caio", ciclo=self.turma)
        resp.atribuir_perseverantes(self.marina.pk, [self.ana.pk], HOJE)
        resp.atribuir_perseverantes(self.joao.pk, [self.bia.pk], HOJE)

    def test_formador_abre_com_so_os_meus_marcado_e_pode_ver_todos(self):
        self.client.force_login(self.usuario)
        meus = self.client.get(URL, {"ciclo": self.turma.pk})
        self.assertContains(meus, "Ana")
        self.assertNotContains(meus, "Bia")
        self.assertContains(meus, '<option value="meus" selected>', html=False)

        todos = self.client.get(URL, {"ciclo": self.turma.pk, "responsavel": "todos"})
        self.assertContains(todos, "Bia")
        self.assertContains(todos, "<td>João</td>", html=True)

    def test_formador_nao_tem_a_opcao_sem_responsavel(self):
        self.client.force_login(self.usuario)
        self.assertNotContains(self.client.get(URL, {"ciclo": self.turma.pk}), 'value="sem"')

    def test_formador_sem_perseverantes_ve_a_tela_vazia_com_ver_todos(self):
        resp.remover_responsavel([self.ana.pk], HOJE)
        self.client.force_login(self.usuario)
        resposta = self.client.get(URL, {"ciclo": self.turma.pk})
        self.assertContains(resposta, "Você ainda não tem perseverantes")
        self.assertContains(resposta, f"?ciclo={self.turma.pk}&amp;responsavel=todos")

    def test_coordenador_abre_com_todos_e_filtra_sem_responsavel(self):
        coord = Usuario.objects.create_user(username="c", password="x", perfil=Usuario.Perfil.COORDENADOR)
        self.client.force_login(coord)
        pagina = self.client.get(URL, {"ciclo": self.turma.pk})
        self.assertContains(pagina, "Bia")
        self.assertContains(pagina, 'value="sem"')
        sem = self.client.get(URL, {"ciclo": self.turma.pk, "responsavel": "sem"})
        self.assertContains(sem, "Caio")
        self.assertNotContains(sem, "Ana")

    def test_o_filtro_nao_muda_a_contagem_da_frequencia(self):
        self.client.force_login(self.usuario)
        pagina = self.client.get(URL, {"ciclo": self.turma.pk, "responsavel": "todos"}).content.decode()
        self.assertEqual(pagina.count("<td>0</td>"), 9)  # 3 perseverantes x 3 contagens

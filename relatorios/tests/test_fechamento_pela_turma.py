from datetime import date

from django.test import TestCase
from django.urls import reverse

from acesso.models import Usuario
from cadastros.models import Ciclo

URL_CICLOS = reverse("cadastros:ciclos")
URL_FECHAMENTO = reverse("relatorios:fechamento")


class FechamentoPelaTurmaTests(TestCase):
    """O relatório de fechamento é aberto pela linha da turma encerrada."""

    def setUp(self):
        self.encerrado = Ciclo.objects.create(
            nome="Turma 2026",
            inicio=date(2026, 2, 1),
            fim=date(2026, 12, 15),
            situacao=Ciclo.Situacao.ENCERRADO,
        )
        self.aberto = Ciclo.objects.create(
            nome="Turma 2027", inicio=date(2027, 2, 1), fim=date(2027, 12, 15)
        )

    def entrar(self, perfil):
        usuario = Usuario.objects.create_user(username=perfil, password="x", perfil=perfil)
        self.client.force_login(usuario)

    def link(self, ciclo):
        return f'href="{URL_FECHAMENTO}?ciclo={ciclo.pk}"'

    def test_turma_encerrada_mostra_o_link_do_fechamento(self):
        self.entrar(Usuario.Perfil.COORDENADOR)
        resposta = self.client.get(URL_CICLOS)
        self.assertContains(resposta, self.link(self.encerrado))
        self.assertContains(resposta, 'Fechamento<span class="so-leitor"> Turma 2026</span>')

    def test_turma_aberta_nao_mostra_o_link(self):
        self.entrar(Usuario.Perfil.COORDENADOR)
        resposta = self.client.get(URL_CICLOS)
        self.assertNotContains(resposta, self.link(self.aberto))
        self.assertNotContains(resposta, 'Fechamento<span class="so-leitor"> Turma 2027</span>')

    def test_formador_nao_ve_o_link(self):
        self.entrar(Usuario.Perfil.FORMADOR)
        resposta = self.client.get(URL_CICLOS)
        self.assertEqual(resposta.status_code, 200)
        self.assertNotContains(resposta, URL_FECHAMENTO)

    def test_abrir_o_link_gera_o_relatorio_da_turma(self):
        self.entrar(Usuario.Perfil.COORDENADOR)
        resposta = self.client.get(f"{URL_FECHAMENTO}?ciclo={self.encerrado.pk}")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.context["relatorio"]["ciclo"], self.encerrado)
        self.assertContains(resposta, "Exportar Excel")

    def test_fechamento_tem_voltar_para_turmas(self):
        self.entrar(Usuario.Perfil.COORDENADOR)
        resposta = self.client.get(URL_FECHAMENTO)
        self.assertContains(resposta, f'<a class="voltar" href="{URL_CICLOS}">')
        self.assertContains(resposta, "Voltar para Turmas")

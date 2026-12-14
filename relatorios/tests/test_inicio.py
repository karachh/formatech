from datetime import date, timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from acesso.models import Usuario
from cadastros.models import Ciclo, Formador, Perseverante
from cronograma import services as cronograma
from cronograma.models import Formacao
from presenca.models import Presenca
from relatorios import services
from responsabilidades import services as responsabilidades

def turma_com_pendencias(inicio):
    """Uma turma com alguém em cada lista. Devolve um objeto com tudo o que foi criado.

    Formações realizadas em inicio+7, +14, +21 (com presença) e +28 (sem presença).
      Bia:   presente, ausente, ausente     -> 2 faltas seguidas, 33%
      Davi:  presente, presente, presente   -> fora das listas
      Eva:   ausente, justificado, presente -> sequência quebrada, 33%
      Fabio: inativo, só faltas             -> fora das listas
    Ana deu as formações; Beto está ativo, sem nenhuma realizada, com uma prevista; Caio está inativo.
    """
    t = type("Turma", (), {})()
    t.ciclo = Ciclo.objects.create(nome="Perseverança", inicio=inicio, fim=inicio + timedelta(days=200))
    t.ana = Formador.objects.create(nome="Ana", inicio_servico=date(2020, 1, 1))
    t.beto = Formador.objects.create(nome="Beto", inicio_servico=date(2020, 1, 1))
    t.caio = Formador.objects.create(nome="Caio", inicio_servico=date(2020, 1, 1), ativo=False)
    realizadas = [
        Formacao.objects.create(
            data=inicio + timedelta(days=7 * n), formador=t.ana, situacao=Formacao.Situacao.REALIZADA, descricao=f"F{n}"
        )
        for n in (1, 2, 3, 4)
    ]
    t.sem_presenca = realizadas[-1]
    t.prevista_beto = Formacao.objects.create(data=inicio + timedelta(days=100), formador=t.beto, descricao="Prevista")
    t.bia, t.davi, t.eva = (Perseverante.objects.create(nome=n, ciclo=t.ciclo) for n in ("Bia", "Davi", "Eva"))
    t.fabio = Perseverante.objects.create(nome="Fabio", ciclo=t.ciclo, ativo=False)
    situacoes = {
        t.bia: ["presente", "ausente", "ausente"],
        t.davi: ["presente", "presente", "presente"],
        t.eva: ["ausente", "justificado", "presente"],
        t.fabio: ["ausente", "ausente", "ausente"],
    }
    for perseverante, lista in situacoes.items():
        for formacao, situacao in zip(realizadas, lista):
            Presenca.objects.create(formacao=formacao, perseverante=perseverante, situacao=situacao)
    return t


class InicioPrecisaDeAtencaoTests(TestCase):
    """O início usa a data real (timezone.localdate), então a turma é montada em volta de hoje."""

    def setUp(self):
        self.hoje = timezone.localdate()
        self.coordenador = Usuario.objects.create_user(username="c", password="x", perfil=Usuario.Perfil.COORDENADOR)
        self.client.force_login(self.coordenador)

    def test_pendencias_sem_as_listas_por_regra(self):
        t = turma_com_pendencias(self.hoje - timedelta(days=40))
        painel = services.painel_do_coordenador(self.hoje)
        self.assertNotIn("listas_com_itens", painel)
        self.assertEqual(painel["sem_presenca"], [t.sem_presenca])

        resposta = self.client.get(reverse("acesso:home"))
        self.assertContains(resposta, reverse("presenca:lancar_presenca", args=[t.sem_presenca.pk]))
        self.assertNotContains(resposta, "faltas seguidas</span>")
        self.assertNotContains(resposta, "Todas as listas")
        self.assertNotContains(resposta, "Nada pendente")

    def test_tela_de_listas_nao_existe_mais(self):
        self.assertEqual(self.client.get("/relatorios/listas/").status_code, 404)

    def test_tudo_zerado_mostra_nada_pendente(self):
        ciclo = Ciclo.objects.create(nome="Calma", inicio=self.hoje - timedelta(days=30), fim=self.hoje + timedelta(days=30))
        ana = Formador.objects.create(nome="Ana", inicio_servico=date(2020, 1, 1))
        formacao = Formacao.objects.create(
            data=self.hoje - timedelta(days=7), formador=ana, situacao=Formacao.Situacao.REALIZADA, descricao="F"
        )
        bia = Perseverante.objects.create(nome="Bia", ciclo=ciclo)
        responsabilidades.atribuir_perseverantes(ana.pk, [bia.pk], self.hoje)
        responsabilidades.definir_frentes_do_formador(
            ana.pk, ciclo.pk, [responsabilidades.cadastrar_frente("Ruah").pk]
        )
        Presenca.objects.create(formacao=formacao, perseverante=bia, situacao="presente")

        painel = services.painel_do_coordenador(self.hoje)
        self.assertEqual((painel["sem_presenca"], painel["sem_formador"]), ([], []))
        resposta = self.client.get(reverse("acesso:home"))
        self.assertContains(resposta, "Nada pendente")
        self.assertNotContains(resposta, "Precisa de atenção")


class InicioDoFormadorTests(TestCase):
    def setUp(self):
        self.hoje = timezone.localdate()
        Ciclo.objects.create(nome="Atual", inicio=self.hoje - timedelta(days=30), fim=self.hoje + timedelta(days=60))
        self.ana = Formador.objects.create(nome="Ana", inicio_servico=date(2020, 1, 1))
        self.beto = Formador.objects.create(nome="Beto", inicio_servico=date(2020, 1, 1))
        self.usuario_ana = Usuario.objects.create_user(username="ana", password="x", perfil=Usuario.Perfil.FORMADOR)
        self.usuario_beto = Usuario.objects.create_user(username="beto", password="x", perfil=Usuario.Perfil.FORMADOR)
        Formador.objects.filter(pk=self.ana.pk).update(usuario=self.usuario_ana)
        Formador.objects.filter(pk=self.beto.pk).update(usuario=self.usuario_beto)
        self.formacao = Formacao.objects.create(data=self.hoje + timedelta(days=10), formador=self.ana, descricao="Oração")

    def test_trocas_que_envolvem_o_formador(self):
        cronograma.trocar_formador(self.formacao.pk, self.beto.pk)

        quem_entrou = services.painel_do_formador(self.usuario_beto.pk, self.hoje)
        self.assertEqual(quem_entrou["minha_proxima"], self.formacao)
        [(formacao, troca, entrou)] = quem_entrou["minhas_trocas"]
        self.assertEqual((formacao, troca.formador_anterior, entrou), (self.formacao, self.ana, True))

        quem_saiu = services.painel_do_formador(self.usuario_ana.pk, self.hoje)
        self.assertIsNone(quem_saiu["minha_proxima"])
        self.assertFalse(quem_saiu["minhas_trocas"][0][2])

        self.client.force_login(self.usuario_ana)
        resposta = self.client.get(reverse("acesso:home"))
        self.assertContains(resposta, "Você saiu")
        self.assertContains(resposta, "agora com Beto")

    def test_sem_troca_mostra_a_tela_vazia(self):
        self.client.force_login(self.usuario_ana)
        resposta = self.client.get(reverse("acesso:home"))
        self.assertEqual(resposta.context["painel"]["minhas_trocas"], [])
        self.assertContains(resposta, "Nenhuma troca com você")

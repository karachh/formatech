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

URL = reverse("relatorios:listas")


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


def por_chave(listas):
    return {lista["chave"]: lista["itens"] for lista in listas}


class ListasDaTurmaTests(TestCase):
    def setUp(self):
        self.t = turma_com_pendencias(date(2027, 2, 1))
        self.listas = por_chave(services.listas_da_turma(self.t.ciclo))

    def test_faltas_seguidas(self):
        self.assertEqual(self.listas[services.LISTA_FALTAS_SEGUIDAS], [(self.t.bia, 2, None)])

    def test_frequencia_abaixo_de_75(self):
        self.assertEqual(self.listas[services.LISTA_FREQUENCIA_BAIXA], [(self.t.bia, 33, None), (self.t.eva, 33, None)])

    def test_formadores_ativos_sem_formacao_realizada(self):
        self.assertEqual(self.listas[services.LISTA_FORMADORES_SEM_FORMACAO], [(self.t.beto, self.t.prevista_beto)])

    def test_formacoes_realizadas_sem_presenca(self):
        self.assertEqual(self.listas[services.LISTA_SEM_PRESENCA], [self.t.sem_presenca])

    def test_formacao_sem_lancamento_nao_quebra_a_sequencia(self):
        # A última realizada não tem presença: as faltas de Bia continuam seguidas.
        Presenca.objects.create(formacao=self.t.sem_presenca, perseverante=self.t.bia, situacao="ausente")
        listas = por_chave(services.listas_da_turma(self.t.ciclo))
        self.assertEqual(listas[services.LISTA_FALTAS_SEGUIDAS], [(self.t.bia, 3, None)])
        self.assertEqual(listas[services.LISTA_SEM_PRESENCA], [])

    def test_formacao_prevista_e_cancelada_nao_entram_nas_faltas(self):
        cancelada = Formacao.objects.create(
            data=date(2027, 3, 15), situacao=Formacao.Situacao.CANCELADA, descricao="Cancelada"
        )
        Presenca.objects.create(formacao=cancelada, perseverante=self.t.davi, situacao="ausente")
        prevista = Formacao.objects.create(data=date(2027, 3, 16), descricao="Prevista")
        Presenca.objects.create(formacao=prevista, perseverante=self.t.davi, situacao="ausente")
        self.assertEqual(por_chave(services.listas_da_turma(self.t.ciclo))[services.LISTA_FALTAS_SEGUIDAS], [(self.t.bia, 2, None)])

    def test_nada_e_guardado(self):
        # RN005/RN006: calcular as listas não grava nada.
        antes = (Presenca.objects.count(), Formacao.objects.count())
        services.listas_da_turma(self.t.ciclo)
        self.assertEqual((Presenca.objects.count(), Formacao.objects.count()), antes)


class TelaListasTests(TestCase):
    def setUp(self):
        self.t = turma_com_pendencias(date(2027, 2, 1))
        self.coordenador = Usuario.objects.create_user(username="c", password="x", perfil=Usuario.Perfil.COORDENADOR)
        self.client.force_login(self.coordenador)

    def test_mostra_cada_lista_com_contagem_regra_e_acoes(self):
        resposta = self.client.get(URL, {"ciclo": self.t.ciclo.pk})
        self.assertEqual(resposta.status_code, 200)
        for titulo in ("Faltas seguidas", "Frequência baixa", "Formadores sem formação na turma", "Formações sem presença"):
            self.assertContains(resposta, titulo)
        self.assertContains(resposta, "presença ou falta justificada interrompem a sequência")
        self.assertContains(resposta, reverse("cadastros:editar_perseverante", args=[self.t.bia.pk]))
        self.assertContains(resposta, reverse("presenca:lancar_presenca", args=[self.t.sem_presenca.pk]))
        self.assertContains(resposta, "33%")
        self.assertNotContains(resposta, "Fabio")
        self.assertNotContains(resposta, "Ninguém nesta lista")

    def test_lista_vazia_diz_ninguem_nesta_lista(self):
        Presenca.objects.exclude(situacao="presente").update(situacao="presente")
        resposta = self.client.get(URL, {"ciclo": self.t.ciclo.pk})
        self.assertContains(resposta, "Ninguém nesta lista", count=2)

    def test_sem_escolha_abre_a_turma_mais_recente_quando_nao_ha_turma_hoje(self):
        resposta = self.client.get(URL)
        self.assertEqual(resposta.context["ciclo"], self.t.ciclo)

    def test_sem_escolha_abre_a_turma_de_hoje(self):
        hoje = timezone.localdate()
        atual = Ciclo.objects.create(nome="Atual", inicio=hoje - timedelta(days=5), fim=hoje + timedelta(days=5))
        self.assertEqual(self.client.get(URL).context["ciclo"], atual)

    def test_turma_invalida_da_404(self):
        self.assertEqual(self.client.get(URL, {"ciclo": "999"}).status_code, 404)
        self.assertEqual(self.client.get(URL, {"ciclo": "abc"}).status_code, 404)

    def test_sem_turma_cadastrada_mostra_a_tela_vazia(self):
        Presenca.objects.all().delete()
        Perseverante.objects.all().delete()
        self.t.ciclo.delete()
        resposta = self.client.get(URL)
        self.assertContains(resposta, "Nenhuma turma cadastrada")

    def test_menu_do_coordenador_tem_listas(self):
        resposta = self.client.get(reverse("acesso:home"))
        self.assertContains(resposta, f'href="{URL}"')

    def test_formador_nao_tem_listas_no_menu(self):
        formador = Usuario.objects.create_user(username="f", password="x", perfil=Usuario.Perfil.FORMADOR)
        self.client.force_login(formador)
        self.assertNotContains(self.client.get(reverse("acesso:home")), f'href="{URL}"')


class InicioPrecisaDeAtencaoTests(TestCase):
    """O início usa a data real (timezone.localdate), então a turma é montada em volta de hoje."""

    def setUp(self):
        self.hoje = timezone.localdate()
        self.coordenador = Usuario.objects.create_user(username="c", password="x", perfil=Usuario.Perfil.COORDENADOR)
        self.client.force_login(self.coordenador)

    def test_painel_resume_as_listas_com_alguem(self):
        t = turma_com_pendencias(self.hoje - timedelta(days=40))
        painel = services.painel_do_coordenador(self.hoje)
        chaves = [lista["chave"] for lista in painel["listas_com_itens"]]
        # A lista de formações sem presença já aparece item a item em sem_presenca.
        self.assertEqual(
            chaves,
            [services.LISTA_FALTAS_SEGUIDAS, services.LISTA_FREQUENCIA_BAIXA, services.LISTA_FORMADORES_SEM_FORMACAO],
        )
        self.assertEqual(painel["sem_presenca"], [t.sem_presenca])

        resposta = self.client.get(reverse("acesso:home"))
        self.assertContains(resposta, f"{URL}?ciclo={t.ciclo.pk}#{services.LISTA_FALTAS_SEGUIDAS}")
        self.assertContains(resposta, "Ver a lista de frequência baixa")
        self.assertContains(resposta, reverse("presenca:lancar_presenca", args=[t.sem_presenca.pk]))
        self.assertNotContains(resposta, "Nada pendente")

    def test_itens_zerados_nao_aparecem(self):
        t = turma_com_pendencias(self.hoje - timedelta(days=40))
        Presenca.objects.exclude(situacao="presente").update(situacao="presente")
        resposta = self.client.get(reverse("acesso:home"))
        self.assertNotContains(resposta, "Ver a lista de faltas seguidas")
        self.assertNotContains(resposta, "Ver a lista de frequência baixa")
        self.assertContains(resposta, "Ver a lista de formadores sem formação na turma")
        self.assertContains(resposta, reverse("presenca:lancar_presenca", args=[t.sem_presenca.pk]))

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
        self.assertEqual((painel["listas_com_itens"], painel["sem_presenca"], painel["sem_formador"]), ([], [], []))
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

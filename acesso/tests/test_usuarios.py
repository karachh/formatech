from datetime import date

from django.test import TestCase
from django.urls import reverse

from acesso import services
from acesso.models import Usuario
from cadastros.models import Formador

URL = reverse("acesso:usuarios")
SENHA = "Retiro-de-Carnaval-2027"


def editar(usuario):
    return reverse("acesso:editar_usuario", args=[usuario.pk])


def senha(usuario):
    return reverse("acesso:redefinir_senha", args=[usuario.pk])


class UsuariosTests(TestCase):
    def setUp(self):
        self.coordenador = Usuario.objects.create_user(
            username="coord", password=SENHA, perfil=Usuario.Perfil.COORDENADOR
        )
        self.ana = Usuario.objects.create_user(username="ana", password=SENHA, perfil=Usuario.Perfil.FORMADOR)
        self.client.force_login(self.coordenador)

    def criar(self, username="bia", perfil="formador", senha=SENHA, confirmacao=SENHA):
        dados = {"username": username, "perfil": perfil, "senha": senha, "confirmacao": confirmacao}
        return self.client.post(URL, dados, follow=True)

    def test_formador_nao_acessa(self):
        self.client.force_login(self.ana)
        self.assertEqual(self.client.get(URL).status_code, 403)
        self.assertEqual(self.client.get(editar(self.ana)).status_code, 403)
        self.assertEqual(self.client.post(senha(self.ana)).status_code, 403)

    def test_lista_mostra_perfil_e_formador_ligado(self):
        Formador.objects.create(nome="Ana Souza", inicio_servico=date(2025, 1, 1), ff1=True, usuario=self.ana)
        resposta = self.client.get(URL)
        self.assertContains(resposta, "<td>Ana Souza</td>", html=True)
        self.assertContains(resposta, "<td>Coordenador</td>", html=True)

    def test_menu_do_coordenador_tem_usuarios(self):
        self.assertContains(self.client.get(reverse("acesso:home")), URL)

    def test_cria_usuario_que_consegue_entrar(self):
        resposta = self.criar(perfil="coordenador")
        self.assertContains(resposta, "Usuário “bia” criado.")
        self.assertEqual(Usuario.objects.get(username="bia").perfil, Usuario.Perfil.COORDENADOR)
        self.client.logout()
        self.assertTrue(self.client.login(username="bia", password=SENHA))

    def test_senhas_diferentes_nao_criam(self):
        resposta = self.criar(confirmacao="outra-coisa-2027")
        self.assertContains(resposta, services.MENSAGEM_SENHAS_DIFERENTES)
        self.assertFalse(Usuario.objects.filter(username="bia").exists())

    def test_recusa_senha_simples_com_o_motivo(self):
        resposta = self.criar(senha="123", confirmacao="123")
        self.assertContains(resposta, "pelo menos 8 caracteres")
        self.assertFalse(Usuario.objects.filter(username="bia").exists())

    def test_login_repetido_vira_mensagem(self):
        resposta = self.criar(username="ana")
        self.assertContains(resposta, services.MENSAGEM_LOGIN_EM_USO)
        self.assertEqual(Usuario.objects.filter(username="ana").count(), 1)

    def test_login_invalido_e_recusado(self):
        resposta = self.criar(username="com espaço")
        self.assertTrue(resposta.context["form"].errors["username"])
        self.assertFalse(Usuario.objects.filter(username="com espaço").exists())

    def test_edita_perfil_e_desativa(self):
        self.client.post(editar(self.ana), {"perfil": "coordenador"})
        self.ana.refresh_from_db()
        self.assertEqual(self.ana.perfil, Usuario.Perfil.COORDENADOR)
        self.assertFalse(self.ana.is_active)
        self.client.logout()
        self.assertFalse(self.client.login(username="ana", password=SENHA))

    def test_coordenador_nao_tira_o_proprio_perfil(self):
        resposta = self.client.post(editar(self.coordenador), {"perfil": "formador", "ativo": "on"})
        self.assertContains(resposta, "Você não pode tirar o próprio perfil de coordenador.")
        self.coordenador.refresh_from_db()
        self.assertEqual(self.coordenador.perfil, Usuario.Perfil.COORDENADOR)

    def test_coordenador_nao_desativa_o_proprio_login(self):
        resposta = self.client.post(editar(self.coordenador), {"perfil": "coordenador"})
        self.assertContains(resposta, "Você não pode desativar o próprio login.")
        self.coordenador.refresh_from_db()
        self.assertTrue(self.coordenador.is_active)

    def test_redefine_senha(self):
        nova = "Outra-Senha-Forte-2028"
        resposta = self.client.post(senha(self.ana), {"senha": nova, "confirmacao": nova}, follow=True)
        self.assertContains(resposta, "Senha de “ana” redefinida.")
        self.client.logout()
        self.assertTrue(self.client.login(username="ana", password=nova))

    def test_redefinir_com_senhas_diferentes_mostra_erro_na_tela(self):
        resposta = self.client.post(senha(self.ana), {"senha": SENHA, "confirmacao": "x"})
        self.assertContains(resposta, services.MENSAGEM_SENHAS_DIFERENTES)
        self.ana.refresh_from_db()
        self.assertTrue(self.ana.check_password(SENHA))

    def test_usuario_inexistente_da_404(self):
        self.assertEqual(self.client.get(reverse("acesso:editar_usuario", args=[999_999])).status_code, 404)


class ExcluirUsuarioTests(TestCase):
    def setUp(self):
        self.coordenador = Usuario.objects.create_user(
            username="coord", password=SENHA, perfil=Usuario.Perfil.COORDENADOR
        )
        self.ana = Usuario.objects.create_user(username="ana", password=SENHA, perfil=Usuario.Perfil.FORMADOR)
        self.client.force_login(self.coordenador)

    def test_exclui_login_e_mantem_o_formador(self):
        formador = Formador.objects.create(nome="Ana Souza", inicio_servico=date(2025, 1, 1), usuario=self.ana)
        resposta = self.client.post(reverse("acesso:excluir_usuario", args=[self.ana.pk]), follow=True)
        self.assertContains(resposta, "Usuário “ana” excluído.")
        self.assertFalse(Usuario.objects.filter(pk=self.ana.pk).exists())
        formador.refresh_from_db()
        self.assertIsNone(formador.usuario_id)

    def test_nao_exclui_o_proprio_login(self):
        resposta = self.client.post(reverse("acesso:excluir_usuario", args=[self.coordenador.pk]), follow=True)
        self.assertContains(resposta, "Você não pode excluir o próprio login.")
        self.assertTrue(Usuario.objects.filter(pk=self.coordenador.pk).exists())


class NomeDoUsuarioTests(TestCase):
    def setUp(self):
        self.coordenador = Usuario.objects.create_user(
            username="caua.karach", password=SENHA, perfil=Usuario.Perfil.COORDENADOR
        )
        self.client.force_login(self.coordenador)

    def test_saudacao_usa_so_o_primeiro_nome(self):
        self.coordenador.nome = "Cauã Karach"
        self.coordenador.save()
        resposta = self.client.get(reverse("acesso:home"))
        self.assertContains(resposta, "Paz e bem, Cauã")
        self.assertNotContains(resposta, "Paz e bem, Cauã Karach")

    def test_sem_nome_a_saudacao_usa_o_login(self):
        self.assertContains(self.client.get(reverse("acesso:home")), "Paz e bem, caua.karach")

    def test_cria_usuario_com_nome(self):
        dados = {"username": "bia", "nome": "  Beatriz Lima ", "perfil": "formador", "senha": SENHA, "confirmacao": SENHA}
        self.client.post(URL, dados)
        self.assertEqual(Usuario.objects.get(username="bia").nome, "Beatriz Lima")

    def test_edita_o_nome_pela_tela(self):
        dados = {"nome": "Cauã Karach", "perfil": "coordenador", "ativo": "on"}
        self.client.post(editar(self.coordenador), dados)
        self.coordenador.refresh_from_db()
        self.assertEqual(self.coordenador.nome, "Cauã Karach")

    def test_lista_mostra_a_coluna_nome(self):
        self.coordenador.nome = "Cauã Karach"
        self.coordenador.save()
        resposta = self.client.get(URL)
        self.assertContains(resposta, "<td>Cauã Karach</td>", html=True)
        self.assertContains(resposta, "<td>—</td>", html=True)

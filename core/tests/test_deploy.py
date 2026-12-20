"""Deploy na Vercel: o pyproject.toml repete o requirements.txt, e o build.py só mexe no banco em produção."""
import importlib.util
import json
import os
import subprocess
import sys
import tomllib

from django.conf import settings
from django.test import Client, SimpleTestCase, override_settings
from django.urls import reverse

RAIZ = settings.BASE_DIR


def carregar_build():
    spec = importlib.util.spec_from_file_location("build_vercel", RAIZ / "build.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


class DependenciasTests(SimpleTestCase):
    def test_pyproject_e_requirements_tem_as_mesmas_dependencias(self):
        requirements = [linha.strip() for linha in (RAIZ / "requirements.txt").read_text().splitlines() if linha.strip()]
        pyproject = tomllib.loads((RAIZ / "pyproject.toml").read_text())
        self.assertEqual(sorted(pyproject["project"]["dependencies"]), sorted(requirements))

    def test_vercel_roda_o_build_py(self):
        pyproject = tomllib.loads((RAIZ / "pyproject.toml").read_text())
        self.assertEqual(pyproject["tool"]["vercel"]["scripts"]["build"], "python build.py")


class BuildTests(SimpleTestCase):
    def test_producao_migra_e_carrega_so_se_vazio(self):
        self.assertEqual(
            carregar_build().comandos({"VERCEL_ENV": "production"}),
            [["migrate", "--noinput"], ["carregar_frentes", "--se-vazio"], ["carregar_ministerios", "--se-vazio"]],
        )

    def test_preview_e_local_nao_mexem_no_banco(self):
        build = carregar_build()
        for ambiente in ({"VERCEL_ENV": "preview"}, {"VERCEL_ENV": "development"}, {}):
            with self.subTest(ambiente=ambiente):
                self.assertEqual(build.comandos(ambiente), [])

    def test_conexao_direta_aceita_o_nome_com_prefixo(self):
        build = carregar_build()
        self.assertEqual(build.conexao_direta({"FORMATECH_DATABASE_URL_UNPOOLED": "direta"}), "direta")
        self.assertEqual(
            build.conexao_direta({"DATABASE_URL_UNPOOLED": "a", "FORMATECH_DATABASE_URL_UNPOOLED": "b"}), "a"
        )
        self.assertIsNone(build.conexao_direta({"DATABASE_URL": "pooled"}))


def configuracao_de_producao():
    """Importa o settings num processo à parte, com o ambiente que a Vercel dá."""
    ambiente = {
        **os.environ,
        "DEBUG": "False",
        "VERCEL": "1",
        "SECRET_KEY": "so-para-o-teste",
        "DATABASE_URL": "postgresql://u:s@localhost/b",
        "ALLOWED_HOSTS": "",
        "CSRF_TRUSTED_ORIGINS": "",
    }
    codigo = (
        "import json; from config import settings as s; "
        "print(json.dumps([s.ALLOWED_HOSTS, s.CSRF_TRUSTED_ORIGINS, s.SECURE_HSTS_SECONDS]))"
    )
    saida = subprocess.run(
        [sys.executable, "-c", codigo], cwd=RAIZ, env=ambiente, capture_output=True, text=True, check=True
    )
    return json.loads(saida.stdout)


class SegurancaEmProducaoTests(SimpleTestCase):
    def test_sem_curinga_de_csrf_e_com_hsts(self):
        hosts, origens, hsts = configuracao_de_producao()
        self.assertEqual(hosts, [".vercel.app"])
        self.assertEqual(origens, [])
        self.assertEqual(hsts, 60 * 60 * 24 * 30)

    @override_settings(ALLOWED_HOSTS=[".vercel.app"], CSRF_TRUSTED_ORIGINS=[])
    def test_csrf_aceita_o_proprio_endereco_e_recusa_outro_vercel_app(self):
        cliente = Client(enforce_csrf_checks=True, HTTP_HOST="formatech.vercel.app")
        cliente.get(reverse("acesso:login"), secure=True)
        token = cliente.cookies["csrftoken"].value
        # Formulário vazio: passa (ou não) pelo CSRF sem tocar no banco.
        for origem, recusado in (("https://formatech.vercel.app", False), ("https://outro.vercel.app", True)):
            with self.subTest(origem=origem):
                resposta = cliente.post(
                    reverse("acesso:login"), {"csrfmiddlewaretoken": token}, secure=True, HTTP_ORIGIN=origem
                )
                self.assertEqual(resposta.status_code == 403, recusado)

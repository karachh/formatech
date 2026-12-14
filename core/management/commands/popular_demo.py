"""Preenche um banco VAZIO com uma turma fictícia completa, para explorar o sistema.

Usa os serviços de cada módulo, como as telas: as mesmas regras valem para os dados de demonstração.
"""
import random
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from acesso import services as acesso
from acesso.models import Usuario
from cadastros import services as cadastros
from cronograma import services as cronograma
from cronograma.models import Formacao
from presenca import services as presenca
from presenca.models import Presenca
from responsabilidades import services as responsabilidades

LOGIN_FORMADOR = "formador.demo"

FORMADORES = [
    # (nome, anos de serviço, FF1, FF2)
    ("Marina Alves", 6, True, True),
    ("João Pedro Lima", 4, True, False),
    ("Ana Beatriz Souza", 3, True, False),
    ("Lucas Ferreira", 2, False, False),
    ("Débora Martins", 5, True, True),
    ("Rafael Costa", 1, False, False),
]

PERSEVERANTES = [
    "Bia Carvalho", "Caio Rocha", "Duda Nunes", "Enzo Prado", "Gabi Lopes", "Heitor Reis",
    "Isa Moreira", "Júlia Campos", "Léo Batista", "Manu Ribeiro", "Nico Araújo", "Olívia Duarte",
]

# Encontros sem tema da apostila, intercalados no cronograma.
ENCONTROS_LIVRES = ["Noite de louvor e adoração", "Dinâmica de grupo", "Retiro de meio de ano"]

INDICADOS = [
    ("Rafaela Moura", ("ignis", "ruah"), "Veio ao último RUAH com a irmã."),
    ("Thiago Barros", ("ignis",), ""),
    ("Álvaro Siqueira", ("ignis", "ruah", "flamma"), "Toca violão; pode ajudar no ministério de música."),
    ("Bruna Teixeira", (), "Indicação da Duda."),
    ("Camila Antunes", ("ignis", "ruah", "flamma", "solis"), ""),
    ("Diego Fontes", ("ruah",), "Trabalha aos sábados de manhã."),
    ("Elisa Prates", ("ignis", "flamma"), ""),
    ("Fábio Nogueira", ("solis",), "Mudou de cidade recentemente."),
]

# Frentes de cada formador, na ordem de FORMADORES. O último fica sem frente, de propósito.
FRENTES_DOS_FORMADORES = [
    ["Perseverança", "Formação integral"],
    ["Formação de servos"],
    ["Consagração à Nossa Senhora", "Perseverança"],
    ["Ruah"],
    ["Formação de servos", "Ruah"],
    [],
]

# Quantos perseverantes cada formador recebe no início da turma, na ordem de PERSEVERANTES
# (depois, um passa do 2º para o 1º: veja a troca no fim de _responsabilidades).
# Sobram 2 ativos sem responsável, de propósito (o último perseverante é o inativo).
CARGA_DOS_FORMADORES = [3, 2, 2, 1, 1, 0]


class Command(BaseCommand):
    help = ("Preenche um banco vazio com dados fictícios "
            "(turma, formadores, cronograma, presenças, nomes para GP, frentes e acompanhamento).")

    def add_arguments(self, parser):
        parser.add_argument(
            "--senha",
            help=f"Senha do login '{LOGIN_FORMADOR}'. Sem ela, uma senha aleatória é gerada e mostrada no fim.",
        )
        parser.add_argument(
            "--permitir-producao",
            action="store_true",
            help="Roda mesmo com DEBUG=False. Use só num banco de demonstração, nunca no banco real.",
        )

    def handle(self, *args, senha=None, permitir_producao=False, **opcoes):
        if not settings.DEBUG and not permitir_producao:
            raise CommandError(
                "DEBUG está desligado: isto parece o banco de produção. "
                "Se for mesmo um banco só de demonstração, rode de novo com --permitir-producao."
            )
        if cadastros.listar_ciclos() or cadastros.listar_formadores() or cadastros.listar_indicados():
            raise CommandError(
                "O banco já tem turmas, formadores ou nomes para GP. "
                "O demo só preenche um banco vazio, para nunca misturar dados fictícios com reais."
            )

        senha_gerada = senha is None
        senha = senha or secrets.token_urlsafe(12)
        sorteio = random.Random(2026)  # sempre os mesmos dados para o mesmo dia
        hoje = timezone.localdate()

        call_command("carregar_temas", stdout=self.stdout)
        call_command("carregar_frentes", stdout=self.stdout)
        try:
            with transaction.atomic():
                resumo = self._popular(hoje, senha, sorteio)
        except ValidationError as erro:
            raise CommandError(f"Os dados de demonstração foram recusados: {'; '.join(erro.messages)}")

        self.stdout.write(self.style.SUCCESS("Dados de demonstração criados:"))
        for linha in resumo:
            self.stdout.write(f"  · {linha}")
        if senha_gerada:
            self.stdout.write(f"  · Senha de '{LOGIN_FORMADOR}' (anote, não aparece de novo): {senha}")

    def _popular(self, hoje, senha, sorteio):
        # A turma começa uns seis meses atrás e termina uns três meses à frente: há passado e futuro.
        inicio = hoje - timedelta(days=182)
        fim = hoje + timedelta(days=90)
        turma = cadastros.abrir_ciclo(f"Perseverança {inicio.year} (demonstração)", inicio, fim)

        login = acesso.criar_usuario(LOGIN_FORMADOR, Usuario.Perfil.FORMADOR, senha, senha)
        formadores = []
        for i, (nome, anos, ff1, ff2) in enumerate(FORMADORES):
            formadores.append(cadastros.cadastrar_formador(
                nome, hoje - timedelta(days=365 * anos), ff1=ff1, ff2=ff2,
                usuario_id=login.pk if i == 0 else None,
            ))

        perseverantes = [cadastros.cadastrar_perseverante(nome, turma.pk) for nome in PERSEVERANTES]
        cadastros.inativar_perseverante(perseverantes[-1].pk)  # alguém que deixou a turma

        formacoes = self._cronograma(turma, hoje, formadores, sorteio)
        presencas = self._presencas(formacoes, sorteio)

        for nome, encontros, observacoes in INDICADOS:
            cadastros.cadastrar_indicado(nome, observacoes, **{campo: True for campo in encontros})

        acompanhados = self._responsabilidades(turma, hoje, formadores, perseverantes)

        realizadas = sum(f.situacao == Formacao.Situacao.REALIZADA for f in formacoes)
        previstas = sum(f.situacao == Formacao.Situacao.PREVISTA for f in formacoes)
        return [
            f"Turma “{turma}”, de {inicio:%d/%m/%Y} a {fim:%d/%m/%Y}",
            f"{len(formadores)} formadores; o login '{LOGIN_FORMADOR}' é de {formadores[0]}",
            f"{len(perseverantes)} perseverantes (1 inativo)",
            f"{len(formacoes)} formações aos sábados: {realizadas} realizadas, {previstas} previstas, o resto cancelada",
            f"{presencas} presenças lançadas",
            f"{len(INDICADOS)} nomes para GP",
            f"Frentes distribuídas entre {sum(bool(f) for f in FRENTES_DOS_FORMADORES)} formadores (1 sem frente); "
            f"{acompanhados} perseverantes com responsável, 2 sem",
        ]

    def _responsabilidades(self, turma, hoje, formadores, perseverantes):
        frentes = {frente.nome: frente.pk for frente in responsabilidades.listar_frentes()}
        for formador, nomes in zip(formadores, FRENTES_DOS_FORMADORES):
            if nomes:
                responsabilidades.definir_frentes_do_formador(formador.pk, turma.pk, [frentes[n] for n in nomes])

        ativos = [p for p in perseverantes if p.ativo]
        inicio = 0
        for formador, carga in zip(formadores, CARGA_DOS_FORMADORES):
            if carga:
                ids = [p.pk for p in ativos[inicio:inicio + carga]]
                responsabilidades.atribuir_perseverantes(formador.pk, ids, turma.inicio)
                inicio += carga
        # Uma troca no meio da turma, para o histórico de acompanhamento ter o que mostrar (RN007).
        responsabilidades.atribuir_perseverantes(formadores[0].pk, [ativos[3].pk], hoje - timedelta(days=60))
        return inicio

    def _cronograma(self, turma, hoje, formadores, sorteio):
        temas = [tema for tema in cronograma.listar_temas() if tema.tipo == "apostila"]
        sabado = turma.inicio + timedelta(days=(5 - turma.inicio.weekday()) % 7)
        formacoes, n_tema, n_livre = [], 0, 0
        while sabado <= turma.fim:
            semana = len(formacoes)
            if semana % 6 == 5 or n_tema >= len(temas):
                tema_id, descricao = None, ENCONTROS_LIVRES[n_livre % len(ENCONTROS_LIVRES)]
                n_livre += 1
            else:
                tema_id, descricao = temas[n_tema].pk, ""
                n_tema += 1
            formacao = cronograma.agendar_formacao(sabado, tema_id, None, descricao)

            futura = sabado >= hoje
            # Duas datas futuras ficam sem formador, para aparecerem nas pendências.
            sem_formador = futura and semana % 4 == 3
            if not sem_formador:
                cronograma.escalar_formador(formacao.pk, sorteio.choice(formadores).pk)
            if not futura:
                situacao = Formacao.Situacao.CANCELADA if semana == 7 else Formacao.Situacao.REALIZADA
                cronograma.alterar_situacao(formacao.pk, situacao)
            formacoes.append(cronograma.buscar_formacao(formacao.pk))
            sabado += timedelta(days=7)
        return formacoes

    def _presencas(self, formacoes, sorteio):
        realizadas = [f for f in formacoes if f.situacao == Formacao.Situacao.REALIZADA]
        # A última realizada fica sem presença, para aparecer em "Presença a lançar".
        total = 0
        for formacao in realizadas[:-1]:
            grade = presenca.grade_de_presenca(formacao)
            situacoes = {
                perseverante.pk: sorteio.choices(
                    [Presenca.Situacao.PRESENTE, Presenca.Situacao.AUSENTE, Presenca.Situacao.JUSTIFICADO],
                    weights=[8, 1, 1],
                )[0]
                for perseverante, _ in grade
            }
            presenca.lancar_presencas(formacao.pk, situacoes)
            total += len(situacoes)
        return total

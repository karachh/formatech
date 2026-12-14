from django.core.management.base import BaseCommand

from responsabilidades import services

MINISTERIOS = [
    "Ministério de Música",
    "Artes",
    "Pregação",
    "Cura e Libertação",
    "Comunicação",
    "Intercessão",
    "Promoção Humana",
]


class Command(BaseCommand):
    help = "Cria os ministérios iniciais do grupo de oração (não duplica)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--se-vazio", action="store_true", help="Só carrega se ainda não houver nenhum ministério cadastrado."
        )

    def handle(self, *args, **opcoes):
        criados = services.carregar_ministerios(MINISTERIOS, se_vazio=opcoes["se_vazio"])
        self.stdout.write(self.style.SUCCESS(f"{criados} ministério(s) criado(s)."))

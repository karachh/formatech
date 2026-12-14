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

    def handle(self, *args, **opcoes):
        criados = services.carregar_ministerios(MINISTERIOS)
        self.stdout.write(self.style.SUCCESS(f"{criados} ministério(s) criado(s)."))

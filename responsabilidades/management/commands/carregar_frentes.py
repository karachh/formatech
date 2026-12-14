from django.core.management.base import BaseCommand

from responsabilidades import services

FRENTES = [
    "Perseverança",
    "Formação de servos",
    "Formação integral",
    "Consagração à Nossa Senhora",
    "Ruah",
]


class Command(BaseCommand):
    help = "Cria as frentes iniciais da perseverança (não duplica)."

    def handle(self, *args, **opcoes):
        criadas = services.carregar_frentes(FRENTES)
        self.stdout.write(self.style.SUCCESS(f"{criadas} frente(s) criada(s)."))

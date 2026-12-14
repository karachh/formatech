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

    def add_arguments(self, parser):
        parser.add_argument(
            "--se-vazio", action="store_true", help="Só carrega se ainda não houver nenhuma frente cadastrada."
        )

    def handle(self, *args, **opcoes):
        criadas = services.carregar_frentes(FRENTES, se_vazio=opcoes["se_vazio"])
        self.stdout.write(self.style.SUCCESS(f"{criadas} frente(s) criada(s)."))

"""Os temas da carga inicial (cadastros/dados/temas.csv) vinham em caixa alta.

Troca só os nomes que ainda estão iguais aos da carga: tema renomeado à mão fica como está.
"""

from django.db import migrations

NOMES = {
    "NÓS SOMOS A RENOVAÇÃO CARISMÁTICA CATÓLICA!": "Nós somos a Renovação Carismática Católica!",
    "PRÁTICAS ESPIRITUAIS - PARTE I (ORAÇÃO PESSOAL)": "Práticas espirituais - parte I (oração pessoal)",
    "PRÁTICAS ESPIRITUAIS - PARTE II (ROSÁRIO)": "Práticas espirituais - parte II (Rosário)",
    "PRÁTICAS ESPIRITUAIS - PARTE III (ADORAÇÃO AO SANTÍSSIMO SACRAMENTO)": "Práticas espirituais - parte III (adoração ao Santíssimo Sacramento)",
    "PRÁTICAS ESPIRITUAIS - PARTE IV (SACRAMENTO DA RECONCILIAÇÃO)": "Práticas espirituais - parte IV (sacramento da Reconciliação)",
    "PRÁTICAS ESPIRITUAIS - PARTE V (LECTIO DIVINA)": "Práticas espirituais - parte V (Lectio Divina)",
    "PRÁTICAS ESPIRITUAIS - PARTE VI (JEJUM)": "Práticas espirituais - parte VI (jejum)",
    "A IMPORTÂNCIA DO PERDÃO PARA O SER HUMANO": "A importância do perdão para o ser humano",
    "A REVELAÇÃO PÚBLICA": "A revelação pública",
    "INTRODUÇÃO A SAGRADA ESCRITURA": "Introdução à Sagrada Escritura",
    "SAGRADA TRADIÇÃO": "Sagrada Tradição",
    "SAGRADO MAGISTÉRIO": "Sagrado Magistério",
    "CREDO - SIMBOLO DA FÉ": "Credo - Símbolo da fé",
    "BIOÉTICA NA PERSPECTIVA DA IGREJA CATÓLICA": "Bioética na perspectiva da Igreja Católica",
    "DOGMAS DA IGREJA CATÓLICA": "Dogmas da Igreja Católica",
    "A DOUTRINA CATÓLICA SOBRE OS NOVÍSSIMOS": "A doutrina católica sobre os novíssimos",
    "SOBRE AS INDULGÊNCIAS": "Sobre as indulgências",
    "INTRODUÇÃO A MARIOLOGIA : MARIA NOS EVANGELHOS": "Introdução à mariologia: Maria nos Evangelhos",
    "INTRODUÇÃO A MARIOLOGIA : OS DOGMAS MARIANOS": "Introdução à mariologia: os dogmas marianos",
    "INTRODUÇÃO A MARIOLOGIA : SÍNTESE DO TRATADO DA VERDADEIRA DEVOÇÃO A SANTÍSSIMA VIRGEM": "Introdução à mariologia: síntese do Tratado da Verdadeira Devoção à Santíssima Virgem",
    "INTRODUÇÃO A MARIOLOGIA : O SANTO ROSÁRIO": "Introdução à mariologia: o Santo Rosário",
    "INTRODUÇÃO A MARIOLOGIA : ALGUNS DOS PRINCIPAIS TÍTULOS MARIANOS": "Introdução à mariologia: alguns dos principais títulos marianos",
    "O CULTO AOS SANTOS E A VENERAÇÃO DAS IMAGENS": "O culto aos santos e a veneração das imagens",
    "NA COMPANHIA DOS PADRES DA IGREJA : INTRODUÇÃO A LEITURA PATRÍSTICA": "Na companhia dos Padres da Igreja: introdução à leitura patrística",
    "LITURGIA PARTE POR PARTE": "Liturgia parte por parte",
    "DISCIPULOS MISSIONÁRIOS DE JESUS CRISTO": "Discípulos missionários de Jesus Cristo",
}


def _renomear(apps, de_para):
    Tema = apps.get_model("cadastros", "Tema")
    for antigo, novo in de_para.items():
        # O nome é único: se o novo já existe (cadastrado à mão), deixa o antigo como está.
        if not Tema.objects.filter(nome=novo).exists():
            Tema.objects.filter(nome=antigo).update(nome=novo)


def tirar_caixa_alta(apps, schema_editor):
    _renomear(apps, NOMES)


def voltar_caixa_alta(apps, schema_editor):
    _renomear(apps, {novo: antigo for antigo, novo in NOMES.items()})


class Migration(migrations.Migration):
    dependencies = [
        ("cadastros", "0006_formador_especialidade_perseverante_contato"),
    ]

    operations = [migrations.RunPython(tirar_caixa_alta, voltar_caixa_alta)]

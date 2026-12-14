"""Menu lateral montado conforme o perfil.

Esconder um link não protege a tela: a proteção real são os decorators das views.
"""
from django.urls import reverse

# (rótulo, rota, ícone, rotas que também acendem o item)
COORDENADOR = [
    (None, [
        ("Início", "acesso:home", "bussola", ()),
        ("Cronograma", "cronograma:cronograma", "mural", (
            "cronograma:editar_formacao", "cronograma:escalar_formador",
            "cronograma:trocar_formador", "presenca:lancar_presenca",
            "cronograma:exportar",
        )),
    ]),
    ("Cadastros", [
        ("Turmas", "cadastros:ciclos", "ciclo", ("cadastros:editar_ciclo", "relatorios:fechamento")),
        ("Perseverantes", "cadastros:perseverantes", "turma", ("cadastros:editar_perseverante", "presenca:frequencia")),
        ("Formadores", "cadastros:formadores", "pessoa", (
            "cadastros:editar_formador", "cronograma:carga", "cronograma:historico",
        )),
        ("Responsabilidades", "responsabilidades:responsabilidades", "equipe", ()),
        ("Temas", "cadastros:temas", "livro", ("cadastros:editar_tema",)),
        ("Nomes para GP", "cadastros:indicados", "convite", ()),
        ("Usuários", "acesso:usuarios", "chave", ("acesso:editar_usuario", "acesso:redefinir_senha")),
    ]),
]

# Frequência é aba de Perseverantes, e os temas ministrados ficam no próprio cronograma.
FORMADOR = [
    (None, [
        ("Início", "acesso:home", "bussola", ()),
        ("Cronograma", "cronograma:meu_cronograma", "mural", ()),
        ("Perseverantes", "cadastros:perseverantes", "turma", ("presenca:frequencia",)),
        ("Nomes para GP", "cadastros:indicados", "convite", ()),
    ]),
]


# Atalho "g" + tecla que leva a cada tela (core/static/core/atalhos.js). O formador
# só recebe os atalhos das telas que estão no menu dele.
ATALHOS_IR = {
    "acesso:home": "i",
    "cronograma:cronograma": "c",
    "cronograma:meu_cronograma": "c",
    "cadastros:perseverantes": "p",
    "responsabilidades:responsabilidades": "r",
}

# Pintura ao fundo de cada área do menu: (imagem em core/static, crédito), uma por área.
# O topo de todas as telas é sempre o São Jerônimo (base.html). O cronograma do
# coordenador e o do formador são a mesma área.
AQUINO = ("core/santos/fundo-aquino.jpg", "Carlo Crivelli, Santo Tomás de Aquino (1476)")
SANTOS = {
    "acesso:home": ("core/santos/fundo-getsemani.jpg", "Heinrich Hofmann, Cristo no Getsêmani (1886)"),
    "cronograma:cronograma": AQUINO,
    "cronograma:meu_cronograma": AQUINO,
    "cadastros:ciclos": ("core/santos/fundo-maria.jpg", "Maria em oração (ilustração)"),
    "cadastros:perseverantes": ("core/santos/fundo-miguel.jpg", "São Miguel Arcanjo (ilustração)"),
    "cadastros:formadores": ("core/santos/fundo-jose.jpg", "São José com o Menino (ilustração)"),
    "responsabilidades:responsabilidades": ("core/santos/fundo-mateus.jpg", "Caravaggio, A vocação de São Mateus (1600)"),
    "cadastros:temas": ("core/santos/fundo-sermao.jpg", "Carl Bloch, O Sermão da Montanha (1877)"),
    "cadastros:indicados": ("core/santos/fundo-emaus.jpg", "Caravaggio, A ceia em Emaús (1601)"),
    "acesso:usuarios": ("core/santos/fundo-prodigo.jpg", "Rembrandt, O retorno do filho pródigo (c. 1668)"),
}


def santo_da_area(rota_ativa):
    """Pintura de fundo da área; tela fora das áreas fica sem pintura (None)."""
    santo = SANTOS.get(rota_ativa)
    return {"imagem": santo[0], "credito": santo[1]} if santo else None


def menu(request):
    usuario = getattr(request, "user", None)
    if usuario is None or not usuario.is_authenticated:
        return {}
    atual = request.resolver_match.view_name if request.resolver_match else ""
    estrutura = COORDENADOR if usuario.perfil == usuario.Perfil.COORDENADOR else FORMADOR
    grupos = [
        {
            "titulo": titulo,
            "itens": [
                {
                    "rotulo": rotulo,
                    "url": reverse(rota),
                    "icone": icone,
                    "ativo": atual == rota or atual in extras,
                    "atalho": ATALHOS_IR.get(rota, ""),
                }
                for rotulo, rota, icone, extras in itens
            ],
        }
        for titulo, itens in estrutura
    ]
    atalhos_ir = [(item["atalho"], item["rotulo"]) for grupo in grupos for item in grupo["itens"] if item["atalho"]]
    # A tela ativa pode ser uma subtela (ex.: editar formação); vale a área do item aceso.
    area = next((rota for _, itens in estrutura for _, rota, _, extras in itens if atual == rota or atual in extras), atual)
    return {"menu": grupos, "atalhos_ir": atalhos_ir, "santo": santo_da_area(area)}

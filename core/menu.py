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
        )),
        ("Cobertura da apostila", "cronograma:cobertura", "livro", ()),
        ("Frequência", "presenca:frequencia", "turma", ()),
    ]),
    ("Cadastros", [
        ("Turmas", "cadastros:ciclos", "ciclo", ("cadastros:editar_ciclo",)),
        ("Perseverantes", "cadastros:perseverantes", "turma", ("cadastros:editar_perseverante",)),
        ("Nomes para GP", "cadastros:indicados", "convite", ()),
        ("Formadores", "cadastros:formadores", "pessoa", ("cadastros:editar_formador",)),
        ("Distribuição", "responsabilidades:distribuicao", "equipe", ()),
        ("Temas", "cadastros:temas", "livro", ("cadastros:editar_tema",)),
        ("Usuários", "acesso:usuarios", "chave", ("acesso:editar_usuario", "acesso:redefinir_senha")),
    ]),
    ("Consultas e saídas", [
        ("Listas", "relatorios:listas", "atencao", ()),
        ("Histórico de temas", "cronograma:historico", "historico", ()),
        ("Carga por formador", "cronograma:carga", "carga", ()),
        ("Relatório de fechamento", "relatorios:fechamento", "relatorio", ()),
        ("Exportação", "cronograma:exportar", "exportar", ()),
    ]),
]

FORMADOR = [
    (None, [
        ("Início", "acesso:home", "bussola", ()),
        ("Cronograma", "cronograma:meu_cronograma", "mural", ()),
        ("Frequência", "presenca:frequencia", "turma", ()),
    ]),
    ("Consultas", [
        ("Turmas", "cadastros:ciclos", "ciclo", ()),
        ("Perseverantes", "cadastros:perseverantes", "turma", ()),
        ("Temas que já ministrei", "cronograma:historico", "historico", ()),
    ]),
]


# Atalho "g" + tecla que leva a cada tela (core/static/core/atalhos.js). O formador
# só recebe os atalhos das telas que estão no menu dele.
ATALHOS_IR = {
    "acesso:home": "i",
    "cronograma:cronograma": "c",
    "cronograma:meu_cronograma": "c",
    "cadastros:perseverantes": "p",
    "presenca:frequencia": "f",
    "responsabilidades:distribuicao": "d",
}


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
    return {"menu": grupos, "atalhos_ir": atalhos_ir}

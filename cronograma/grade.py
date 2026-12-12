"""Visão em grade do cronograma: formadores nas linhas, formações da turma nas colunas.

Função pura (NFM001): recebe listas simples já buscadas pelo serviço e não consulta
o banco. Nada é guardado (RN005/RN006): carga e última data saem das formações.
"""


def montar_grade(formacoes, formadores, avisos_por_formacao=None):
    """formacoes: as da turma. formadores: os ativos, na ordem das linhas.

    avisos_por_formacao: {id da formação: [avisos da RN001]}; só para exibir.

    A coluna é a formação, não a data: duas formações no mesmo dia não se sobrepõem.
    Cancelada não é coluna (não acontece) e não entra na carga.
    """
    avisos_por_formacao = avisos_por_formacao or {}
    ativas = sorted((f for f in formacoes if f.situacao != "cancelada"), key=lambda f: (f.data, f.pk))
    colunas = [{"formacao": f, "buraco": f.formador_id is None} for f in ativas]

    linhas = []
    for formador in formadores:
        proprias = [f for f in ativas if f.formador_id == formador.pk]
        celulas = [
            {
                "formacao": f,
                "propria": f.formador_id == formador.pk,
                "avisos": avisos_por_formacao.get(f.pk, []) if f.formador_id == formador.pk else [],
            }
            for f in ativas
        ]
        linhas.append({
            "formador": formador,
            "celulas": celulas,
            "carga": len(proprias),
            "ultima": max((f.data for f in proprias), default=None),
        })

    return {"colunas": colunas, "linhas": linhas, "buracos": sum(c["buraco"] for c in colunas)}

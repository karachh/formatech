from django import template

register = template.Library()

# Parâmetros que só valem para a tela em que foram abertos: trocar de mês os descarta.
DESCARTADOS = ("mes", "data", "tema")


@register.simple_tag(takes_context=True)
def url_do_mes(context, mes=None):
    """A consulta atual (turma, visão, ordem) apontando para outro mês; sem mês, o de hoje."""
    consulta = context["request"].GET.copy()
    for chave in DESCARTADOS:
        consulta.pop(chave, None)
    if mes:
        consulta["mes"] = mes
    return f"?{consulta.urlencode()}" if consulta else context["request"].path


@register.simple_tag(takes_context=True)
def mantidos_do_mes(context):
    """Os (nome, valor) que o seletor de mês (um form GET) leva junto."""
    return [(chave, valor) for chave, valor in context["request"].GET.items() if chave not in DESCARTADOS]

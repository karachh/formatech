from django import template

register = template.Library()


@register.inclusion_tag("core/coluna.html", takes_context=True)
def coluna(context, chave, rotulo, parametro="ordem", classe=""):
    """<th> com link que alterna A→Z / Z→A, preservando os outros parâmetros da página."""
    request = context["request"]
    # A ordem aplicada pela view vale mais que a pedida: um pedido inválido cai no padrão.
    atual = context.get(f"{parametro}_aplicada", request.GET.get(parametro, ""))
    if atual == chave:
        estado, proxima = "crescente", f"-{chave}"
    elif atual == f"-{chave}":
        estado, proxima = "decrescente", chave
    else:
        estado, proxima = "", chave
    consulta = request.GET.copy()
    consulta[parametro] = proxima
    return {
        "rotulo": rotulo,
        "estado": estado,
        "url": f"?{consulta.urlencode()}",
        "classe": classe,
        "aria_sort": {"crescente": "ascending", "decrescente": "descending"}.get(estado, "none"),
    }

from django import template

from core import desfazer

register = template.Library()


@register.simple_tag(takes_context=True)
def registro_desfazer(context, mensagem):
    """O registro válido do botão Desfazer da mensagem, ou None (veja core/desfazer.py)."""
    return desfazer.registro_da_mensagem(context["request"], mensagem)

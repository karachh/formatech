"""O lado do servidor do autosalvar.js (uso em core/README-componentes.md).

O JS envia o form com o cabeçalho `X-Autosalvar: 1` e quer só um JSON de volta;
sem JS, o mesmo form chega sem o cabeçalho e a view segue com messages + redirect.
"""
from django.http import JsonResponse


def pedido_automatico(request):
    return request.headers.get("X-Autosalvar") == "1"


def resposta(erro=None):
    """{"ok": true} ou {"ok": false, "erro": "..."} (status 400)."""
    return JsonResponse({"ok": erro is None, "erro": erro}, status=200 if erro is None else 400)

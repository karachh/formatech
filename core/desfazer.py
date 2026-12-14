"""O "desfazer" logo depois de uma ação (uso em core/README-componentes.md).

A view que fez a ação chama `oferecer()`: o registro fica na sessão e a mensagem
aparece no base.html com o botão "Desfazer". O botão envia um POST com o token para
a `url` guardada, e a view de lá chama `consumir()` e faz o inverso.

O registro é de uso único e vale por 10 minutos. Os `dados` têm de ser JSON simples
(números, textos, listas e dicionários), porque a sessão é gravada em JSON.
"""
import json
import secrets
import time

from django.contrib import messages

CHAVE = "desfazer"
VALIDADE = 10 * 60  # segundos
LIMITE = 20  # registros guardados por sessão; os mais antigos saem primeiro
MARCA = "desfazer"  # extra_tags da mensagem: "desfazer <token>"


def _agora():
    return time.time()


def _validos(registros, agora):
    return [r for r in registros if agora - r["criado"] < VALIDADE]


def oferecer(request, texto, url, dados):
    """Guarda o registro do desfazer, registra a mensagem e devolve o token."""
    dados = json.loads(json.dumps(dados))  # falha já aqui se não for JSON simples
    agora = _agora()
    token = secrets.token_hex(16)
    registros = _validos(request.session.get(CHAVE, []), agora)
    registros.append({"token": token, "texto": texto, "url": url, "dados": dados, "criado": agora})
    request.session[CHAVE] = registros[-LIMITE:]
    messages.success(request, texto, extra_tags=f"{MARCA} {token}")
    return token


def registro_da_mensagem(request, mensagem):
    """O registro ainda válido do botão Desfazer desta mensagem, ou None."""
    marca, _, token = (mensagem.extra_tags or "").partition(" ")
    if marca != MARCA:
        return None
    return next((r for r in _validos(request.session.get(CHAVE, []), _agora()) if r["token"] == token), None)


def consumir(request, token):
    """Devolve os dados do token e apaga o registro. None se não existe, já foi usado ou expirou."""
    agora = _agora()
    registros = _validos(request.session.get(CHAVE, []), agora)
    achado = next((r for r in registros if token and r["token"] == token), None)
    restantes = [r for r in registros if r is not achado]
    if restantes:
        request.session[CHAVE] = restantes
    else:
        request.session.pop(CHAVE, None)
    return achado["dados"] if achado else None

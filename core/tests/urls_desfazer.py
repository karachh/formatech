"""Urlconf só dos testes do desfazer: as rotas do app mais duas views que oferecem e consomem."""
from django.http import JsonResponse
from django.shortcuts import redirect
from django.urls import path, reverse

from config.urls import urlpatterns as rotas_do_app
from core import desfazer


def oferecer(request):
    desfazer.oferecer(request, "Ação feita.", reverse("teste_desfazer"), {"id": 7})
    return redirect("cadastros:formadores")


def consumir(request):
    return JsonResponse({"dados": desfazer.consumir(request, request.POST.get("token"))})


urlpatterns = rotas_do_app + [
    path("teste/oferecer/", oferecer, name="teste_oferecer"),
    path("teste/desfazer/", consumir, name="teste_desfazer"),
]

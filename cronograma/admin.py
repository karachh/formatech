from django.contrib import admin

from .models import Compromisso, Formacao


@admin.register(Formacao)
class FormacaoAdmin(admin.ModelAdmin):
    list_display = ["data", "tema", "formador", "situacao"]


@admin.register(Compromisso)
class CompromissoAdmin(admin.ModelAdmin):
    list_display = ["inicio", "fim", "horario", "descricao", "etiqueta"]

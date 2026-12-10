from django.contrib import admin

from .models import Ciclo, Tema


@admin.register(Ciclo)
class CicloAdmin(admin.ModelAdmin):
    list_display = ["nome", "inicio", "fim", "situacao"]


admin.site.register(Tema)

from django.contrib import admin

from .models import Presenca


@admin.register(Presenca)
class PresencaAdmin(admin.ModelAdmin):
    list_display = ["formacao", "perseverante", "situacao"]

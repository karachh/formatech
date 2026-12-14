from django.urls import path

from . import views

app_name = 'cadastros'

urlpatterns = [
    path('ciclos/', views.ciclos, name='ciclos'),
    path('ciclos/<int:ciclo_id>/editar/', views.editar_ciclo, name='editar_ciclo'),
    path('ciclos/<int:ciclo_id>/encerrar/', views.encerrar_ciclo, name='encerrar_ciclo'),
    path('ciclos/<int:ciclo_id>/excluir/', views.excluir_ciclo, name='excluir_ciclo'),
    path('temas/', views.temas, name='temas'),
    path('temas/<int:tema_id>/editar/', views.editar_tema, name='editar_tema'),
    path('temas/<int:tema_id>/excluir/', views.excluir_tema, name='excluir_tema'),
    path('formadores/', views.formadores, name='formadores'),
    path('formadores/<int:formador_id>/editar/', views.editar_formador, name='editar_formador'),
    path('formadores/inativar/', views.inativar_formadores, name='inativar_formadores'),
    path('formadores/<int:formador_id>/inativar/', views.inativar_formador, name='inativar_formador'),
    path('formadores/<int:formador_id>/excluir/', views.excluir_formador, name='excluir_formador'),
    path('perseverantes/', views.perseverantes, name='perseverantes'),
    path('perseverantes/<int:perseverante_id>/editar/', views.editar_perseverante, name='editar_perseverante'),
    path('perseverantes/inativar/', views.inativar_perseverantes, name='inativar_perseverantes'),
    path('perseverantes/<int:perseverante_id>/inativar/', views.inativar_perseverante, name='inativar_perseverante'),
    path('perseverantes/<int:perseverante_id>/ativar/', views.ativar_perseverante, name='ativar_perseverante'),
    path('perseverantes/<int:perseverante_id>/excluir/', views.excluir_perseverante, name='excluir_perseverante'),
    path('nomes-gp/', views.indicados, name='indicados'),
    path('nomes-gp/<int:indicado_id>/editar/', views.editar_indicado, name='editar_indicado'),
    path('nomes-gp/<int:indicado_id>/perseverante/', views.tornar_perseverante, name='tornar_perseverante'),
    path('nomes-gp/excluir/', views.excluir_indicados, name='excluir_indicados'),
    path('nomes-gp/<int:indicado_id>/excluir/', views.excluir_indicado, name='excluir_indicado'),
]

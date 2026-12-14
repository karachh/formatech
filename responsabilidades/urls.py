from django.urls import path

from . import views

app_name = "responsabilidades"

urlpatterns = [
    path("distribuicao/", views.distribuicao, name="distribuicao"),
    path("distribuicao/mover/", views.mover, name="mover"),
    path("distribuicao/lote/", views.lote, name="lote"),
    path("distribuicao/desfazer/", views.desfazer_distribuicao, name="desfazer"),
    path("distribuicao/formadores/<int:formador_id>/frentes/", views.salvar_frentes, name="salvar_frentes"),
    path("distribuicao/frentes/nova/", views.cadastrar_frente, name="cadastrar_frente"),
    path("distribuicao/frentes/<int:frente_id>/editar/", views.editar_frente, name="editar_frente"),
    path("distribuicao/frentes/<int:frente_id>/inativar/", views.inativar_frente, name="inativar_frente"),
    path("distribuicao/frentes/<int:frente_id>/reativar/", views.reativar_frente, name="reativar_frente"),
    path("distribuicao/frentes/<int:frente_id>/excluir/", views.excluir_frente, name="excluir_frente"),
]

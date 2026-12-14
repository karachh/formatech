from django.urls import path

from . import views

app_name = "responsabilidades"

urlpatterns = [
    path("responsabilidades/", views.responsabilidades, name="responsabilidades"),
    path("responsabilidades/mover/", views.mover, name="mover"),
    path("responsabilidades/lote/", views.lote, name="lote"),
    path("responsabilidades/desfazer/", views.desfazer_responsaveis, name="desfazer"),
    path("responsabilidades/formadores/<int:formador_id>/frentes/", views.salvar_frentes, name="salvar_frentes"),
    path("responsabilidades/frentes/nova/", views.cadastrar_frente, name="cadastrar_frente"),
    path("responsabilidades/frentes/<int:frente_id>/editar/", views.editar_frente, name="editar_frente"),
    path("responsabilidades/frentes/<int:frente_id>/inativar/", views.inativar_frente, name="inativar_frente"),
    path("responsabilidades/frentes/<int:frente_id>/reativar/", views.reativar_frente, name="reativar_frente"),
    path("responsabilidades/frentes/<int:frente_id>/excluir/", views.excluir_frente, name="excluir_frente"),
    path(
        "responsabilidades/formadores/<int:formador_id>/ministerios/",
        views.salvar_ministerios,
        name="salvar_ministerios",
    ),
    path("responsabilidades/ministerios/novo/", views.cadastrar_ministerio, name="cadastrar_ministerio"),
    path("responsabilidades/ministerios/<int:ministerio_id>/editar/", views.editar_ministerio, name="editar_ministerio"),
    path(
        "responsabilidades/ministerios/<int:ministerio_id>/inativar/",
        views.inativar_ministerio,
        name="inativar_ministerio",
    ),
    path(
        "responsabilidades/ministerios/<int:ministerio_id>/reativar/",
        views.reativar_ministerio,
        name="reativar_ministerio",
    ),
    path(
        "responsabilidades/ministerios/<int:ministerio_id>/excluir/",
        views.excluir_ministerio,
        name="excluir_ministerio",
    ),
    # Endereço antigo da tela, para quem tem o link salvo.
    path("distribuicao/", views.endereco_antigo, name="distribuicao_antiga"),
]

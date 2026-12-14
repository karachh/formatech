from django.urls import path

from . import views

app_name = "acesso"

urlpatterns = [
    path("login/", views.login, name="login"),
    path("logout/", views.logout, name="logout"),
    path("home/", views.home, name="home"),
    path("usuarios/", views.usuarios, name="usuarios"),
    path("usuarios/<int:usuario_id>/editar/", views.editar_usuario, name="editar_usuario"),
    path("usuarios/<int:usuario_id>/senha/", views.redefinir_senha, name="redefinir_senha"),
    path("usuarios/<int:usuario_id>/excluir/", views.excluir_usuario, name="excluir_usuario"),
]

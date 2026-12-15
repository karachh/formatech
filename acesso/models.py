from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q

from core.models import RegistroBase


class Usuario(RegistroBase, AbstractUser):
    class Perfil(models.TextChoices):
        COORDENADOR = "coordenador", "Coordenador"
        FORMADOR = "formador", "Formador"

    perfil = models.CharField(max_length=20, choices=Perfil, default=Perfil.FORMADOR)
    nome = models.CharField(max_length=150, blank=True)

    # O createsuperuser pergunta o perfil; sem isso, o primeiro usuário nasceria formador.
    REQUIRED_FIELDS = ["email", "perfil"]

    class Meta:
        constraints = [
            # choices só vale nos formulários; o CHECK impede outro valor gravado por fora.
            models.CheckConstraint(condition=Q(perfil__in=["coordenador", "formador"]), name="usuario_perfil_valido"),
        ]

    @property
    def primeiro_nome(self):
        """Primeira palavra do nome para saudar; sem nome cadastrado, o login."""
        return (self.nome.split() or [self.username])[0]

    @property
    def is_coordenador(self):
        """Para os templates decidirem o que mostrar; a trava de acesso fica nos decorators."""
        return self.perfil == self.Perfil.COORDENADOR


class TentativaLogin(RegistroBase):
    """Login que falhou. Serve para contar as falhas recentes; criado_em é a hora da tentativa."""

    username = models.CharField(max_length=150)
    ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["username", "criado_em"], name="tentativa_login_usuario"),
            models.Index(fields=["ip", "criado_em"], name="tentativa_login_ip"),
        ]

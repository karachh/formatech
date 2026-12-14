from django import forms

from .models import Usuario


class LoginForm(forms.Form):
    username = forms.CharField(label="Usuário", max_length=150)
    senha = forms.CharField(widget=forms.PasswordInput)


class SenhaForm(forms.Form):
    senha = forms.CharField(widget=forms.PasswordInput, strip=False)
    confirmacao = forms.CharField(label="Confirme a senha", widget=forms.PasswordInput, strip=False)


class UsuarioForm(SenhaForm):
    username = forms.CharField(label="Login", max_length=150)
    nome = forms.CharField(label="Nome", max_length=150, required=False)
    perfil = forms.ChoiceField(choices=Usuario.Perfil.choices, initial=Usuario.Perfil.FORMADOR)

    field_order = ["username", "nome", "perfil", "senha", "confirmacao"]


class EditarUsuarioForm(forms.Form):
    nome = forms.CharField(label="Nome", max_length=150, required=False)
    perfil = forms.ChoiceField(choices=Usuario.Perfil.choices)
    ativo = forms.BooleanField(label="Login ativo", required=False)

from django import forms


class LoginForm(forms.Form):
    username = forms.CharField(label="Usuário", max_length=150)
    senha = forms.CharField(widget=forms.PasswordInput)

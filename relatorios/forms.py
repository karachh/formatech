from django import forms

from core.forms import opcoes


class CicloRelatorioForm(forms.Form):
    ciclo = forms.ChoiceField(
        label="Turma encerrada",
        required=False,
        # "/" foca este campo (core/static/core/atalhos.js).
        widget=forms.Select(attrs={"data-atalho": "busca"}),
    )

    def __init__(self, *args, ciclos=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["ciclo"].choices = opcoes("Selecione uma turma", ciclos)

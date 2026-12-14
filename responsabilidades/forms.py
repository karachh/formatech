from django import forms

from core.forms import opcoes


class TurmaFiltroForm(forms.Form):
    ciclo = forms.ChoiceField(label="Turma", required=False)

    def __init__(self, *args, ciclos=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["ciclo"].choices = opcoes("Selecione uma turma", ciclos)


class FrenteForm(forms.Form):
    nome = forms.CharField(max_length=100)
    descricao = forms.CharField(label="Descrição", max_length=200, required=False)


class MinisterioForm(FrenteForm):
    """Mesmos campos da frente: nome e descrição."""

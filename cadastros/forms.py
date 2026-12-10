from django import forms

from core.forms import opcoes

from .models import Tema

# type="date" mostra o calendário do navegador, que envia a data no formato AAAA-MM-DD.
CAMPO_DATA = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


class CicloForm(forms.Form):
    nome = forms.CharField(max_length=100)
    inicio = forms.DateField(label="Início", widget=CAMPO_DATA)
    fim = forms.DateField(widget=CAMPO_DATA)

    def __init__(self, *args, datas_editaveis=True, **kwargs):
        super().__init__(*args, **kwargs)
        # disabled ignora o valor enviado e usa o initial: as datas voltam como estavam.
        self.fields["inicio"].disabled = self.fields["fim"].disabled = not datas_editaveis


class TemaForm(forms.Form):
    nome = forms.CharField(max_length=150)
    tipo = forms.ChoiceField(choices=Tema.Tipo.choices)
    rotulo = forms.CharField(label="Rótulo na apostila", max_length=50, required=False)


class FormadorForm(forms.Form):
    nome = forms.CharField(max_length=150)
    inicio_servico = forms.DateField(label="Início de serviço", widget=CAMPO_DATA)
    ff1 = forms.BooleanField(label="Formação para formadores 1", required=False)
    ff2 = forms.BooleanField(label="Formação para formadores 2", required=False)
    # O login com que o formador consulta o próprio cronograma.
    usuario_id = forms.ChoiceField(label="Usuário de acesso", required=False)

    def __init__(self, *args, usuarios=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["usuario_id"].choices = opcoes(
            "Sem acesso ao sistema", usuarios, lambda usuario: usuario.username
        )


class CicloFiltroForm(forms.Form):
    ciclo = forms.ChoiceField(label="Turma", required=False)

    def __init__(self, *args, ciclos=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["ciclo"].choices = opcoes("Selecione uma turma", ciclos)


class PerseveranteForm(forms.Form):
    nome = forms.CharField(max_length=150)
    ciclo_id = forms.ChoiceField(label="Turma")

    def __init__(self, *args, ciclos=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["ciclo_id"].choices = opcoes("Selecione uma turma", ciclos)

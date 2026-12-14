from django import forms

from core.forms import opcoes

from .models import ENCONTROS, Tema

# type="date" mostra o calendário do navegador, que envia a data no formato AAAA-MM-DD.
CAMPO_DATA = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
CAMPO_TELEFONE = forms.TextInput(attrs={"type": "tel", "inputmode": "tel", "autocomplete": "off", "placeholder": "(11) 91234-5678"})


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
    especialidade = forms.CharField(
        max_length=100, required=False, widget=forms.TextInput(attrs={"placeholder": "Ex.: música, liturgia, teatro"})
    )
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
    whatsapp = forms.CharField(label="WhatsApp", max_length=20, required=False, widget=CAMPO_TELEFONE)
    observacoes = forms.CharField(label="Observações", required=False, widget=forms.Textarea(attrs={"rows": 2}))

    def __init__(self, *args, ciclos=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["ciclo_id"].choices = opcoes("Selecione uma turma", ciclos)


class IndicadoForm(forms.Form):
    nome = forms.CharField(max_length=150)
    ignis = forms.BooleanField(label="IGNIS", required=False)
    ruah = forms.BooleanField(label="RUAH", required=False)
    flamma = forms.BooleanField(label="FLAMMA", required=False)
    solis = forms.BooleanField(label="SOLIS", required=False)
    whatsapp = forms.CharField(label="WhatsApp", max_length=20, required=False, widget=CAMPO_TELEFONE)
    observacoes = forms.CharField(
        label="Observações", required=False, widget=forms.Textarea(attrs={"rows": 1, "placeholder": "Ex.: amiga da Bia, faz faculdade à noite"})
    )

    def encontros(self):
        """Os campos de encontro, na ordem de ENCONTROS, para o template montar as pílulas."""
        return [self[campo] for campo, _ in ENCONTROS]


class IndicadoFiltroForm(forms.Form):
    # data-atalho="busca": a tecla "/" foca este campo (core/static/core/atalhos.js).
    busca = forms.CharField(
        label="Buscar pelo nome", required=False, widget=forms.TextInput(attrs={"data-atalho": "busca", "type": "search"})
    )
    encontro = forms.ChoiceField(label="Encontro", required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["encontro"].choices = [("", "Todos")] + [
            opcao
            for campo, rotulo in ENCONTROS
            for opcao in ((campo, f"Fez o {rotulo}"), (f"-{campo}", f"Não fez o {rotulo}"))
        ]

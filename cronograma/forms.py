from django import forms

from cadastros.forms import CAMPO_DATA
from cadastros.models import Tema
from core.forms import opcoes
from core.ordenacao import ordenar

from .models import Compromisso, Formacao


def grupos_de_tema(temas):
    """[(rótulo do grupo, [(id, nome)])]: apostila e opcionais em ordem alfabética, sem os grupos vazios."""
    temas, _ = ordenar(temas, "nome", {"nome": lambda tema: tema.nome})
    apostila = [
        (str(tema.pk), f"{tema.nome} (Apostila {tema.rotulo})" if tema.rotulo else tema.nome)
        for tema in temas
        if tema.tipo == Tema.Tipo.APOSTILA
    ]
    opcionais = [(str(tema.pk), tema.nome) for tema in temas if tema.tipo == Tema.Tipo.OPCIONAL]
    return [(rotulo, itens) for rotulo, itens in (("Temas da apostila", apostila), ("Temas opcionais", opcionais)) if itens]


def _opcoes_de_tema(temas):
    """Temas da apostila e opcionais separados, com a opção de deixar em branco."""
    return [("", "Sem tema"), *grupos_de_tema(temas)]


class FormacaoForm(forms.Form):
    """Não há campo de ciclo: o sistema o deriva da data (RN002)."""

    data = forms.DateField(widget=CAMPO_DATA, required=False, help_text="Sem data, ela fica no quadro “Sem data”.")
    tema_id = forms.ChoiceField(label="Tema", required=False)
    descricao = forms.CharField(
        label="Descrição",
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Encontro sem tema da apostila (ex.: Oração, Dinâmica)"}),
    )

    def __init__(self, *args, temas=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["tema_id"].choices = _opcoes_de_tema(temas)


class AgendamentoForm(FormacaoForm):
    """Inclusão: acrescenta o formador. Na edição ele não aparece (a troca tem tela própria)."""

    formador_id = forms.ChoiceField(label="Formador", required=False)

    field_order = ["data", "tema_id", "formador_id", "descricao"]

    def __init__(self, *args, formadores=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["formador_id"].choices = opcoes("A escalar", formadores)


class CompromissoForm(forms.Form):
    """Outro compromisso no calendário: frente da igreja, feriado etc."""

    descricao = forms.CharField(label="Descrição", max_length=200)
    inicio = forms.DateField(label="Data inicial", widget=CAMPO_DATA, required=False)
    fim = forms.DateField(label="Data final", widget=CAMPO_DATA, required=False)
    horario = forms.TimeField(
        label="Horário", required=False, widget=forms.TimeInput(attrs={"type": "time"}, format="%H:%M")
    )
    local = forms.CharField(max_length=200, required=False)
    etiqueta = forms.ChoiceField(choices=Compromisso.Etiqueta.choices, widget=forms.RadioSelect)


class EscalacaoForm(forms.Form):
    formador_id = forms.ChoiceField(label="Formador")

    def __init__(self, *args, formadores=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["formador_id"].choices = opcoes("Selecione um formador", formadores)


class SituacaoForm(forms.Form):
    situacao = forms.ChoiceField(label="Situação", choices=Formacao.Situacao.choices)



class HistoricoFormadorForm(forms.Form):
    formador_id = forms.ChoiceField(label="Formador", required=False)

    def __init__(self, *args, formadores=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["formador_id"].choices = opcoes(
            "Selecione um formador",
            formadores,
            lambda formador: formador.nome if formador.ativo else f"{formador.nome} (inativo)",
        )


class HistoricoTemaForm(forms.Form):
    tema_id = forms.ChoiceField(label="Tema", required=False)

    def __init__(self, *args, temas=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["tema_id"].choices = opcoes("Selecione um tema", temas)

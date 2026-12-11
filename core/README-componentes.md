# Componentes compartilhados

Peças que todas as telas usam. O JS fica em `core/static/core/` e já está incluído no `base.html`. A página tem que funcionar **sem JS**: o script só melhora o que o HTML já faz sozinho. Os estilos ficam no `formatech.css`, na seção "Componentes compartilhados".

## Atalhos de teclado (`atalhos.js`)

| Tecla | Faz | O que pôr no HTML |
|---|---|---|
| `N` | clica no botão principal da tela | `data-atalho="novo"` no botão de cadastrar ou agendar |
| `/` | foca a busca ou o filtro | `data-atalho="busca"` no campo; sem ele, usa o primeiro campo de `form.filtro` |
| `G` + letra | vai para a tela | já está pronto em `core/menu.py` (`ATALHOS_IR`) |
| `?` | abre a ajuda | já está pronto (`core/atalhos.html`) |

Os atalhos não disparam enquanto o foco está num campo ou com uma janela aberta. Para mostrar a tecla no botão (some em telas de toque):

```html
<button type="button" class="botao-novo" data-atalho="novo" aria-keyshortcuts="N" commandfor="dlg-cad" command="show-modal">
  <span class="chip"><svg class="i" aria-hidden="true"><use href="#i-mais"/></svg></span>Cadastrar formador
  <span class="dica-tecla" aria-hidden="true"><kbd>N</kbd></span>
</button>
```

Um `data-atalho="novo"` por tela. Se houver mais de um, vale o primeiro visível.

## Seleção em lote (`lote.js`)

O `<form data-lote>` envolve a tabela. Cada linha tem uma caixa `name="ids"`, e a barra fica **sem** `hidden` no HTML: o JS a esconde quando nada está marcado. Sem JS, a barra fica sempre visível. Cada ação é um botão com `formaction` próprio.

```html
<form method="post" data-lote>
  {% csrf_token %}
  <input type="hidden" name="next" value="{{ request.get_full_path }}">
  <div class="tabela-rolo" tabindex="0" role="region" aria-labelledby="t-lista">
    <table>
      <thead><tr>
        <th scope="col" class="c-sel"><input type="checkbox" data-lote-todos aria-label="Selecionar todos"></th>
        ...
      </tr></thead>
      <tbody>
        {% for formador in formadores %}
          <tr>
            <td class="c-sel"><input type="checkbox" name="ids" value="{{ formador.id }}" aria-label="Selecionar {{ formador.nome }}"></td>
            ...
          </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
  <div class="barra-lote" role="region" aria-label="Ações para os selecionados">
    <span data-lote-contagem aria-live="polite">Ações para os selecionados</span>
    <button type="submit" formaction="{% url 'cadastros:inativar_formadores' %}"
            class="perigo" data-confirmar="Inativar {n} formadores?" data-confirmar-rotulo="Inativar">Inativar</button>
    <button type="button" data-lote-limpar>Limpar seleção</button>
  </div>
</form>
```

- **Shift + clique** marca um intervalo. **Esc** limpa a seleção.
- `data-confirmar="texto"` abre a confirmação (`core/confirmar.html`) antes de enviar. `{n}` vira o número de marcados e `data-confirmar-rotulo` muda o texto do botão de confirmar. Serve para qualquer botão destrutivo, mesmo fora do lote. Sem JS, envia direto.
- **Não ponha um `<form>` dentro do `<form data-lote>`.** Formulário aninhado é HTML inválido e o navegador descarta. Ação de linha que precisa de POST (ex.: "Inativar" de uma linha só) vira `<button type="submit" formaction="..." name="ids" value="{{ id }}">` dentro do mesmo form.

**A view de lote:** lê `request.POST.getlist("ids")`, converte para inteiros e ignora o que não for número. Chama o **serviço** para cada id dentro de `transaction.atomic()` (NFR001), devolve um resumo em `messages` ("3 formadores inativados") e redireciona para o `next` (validado com `url_has_allowed_host_and_scheme`). Lista vazia não é erro: é um `messages.warning` dizendo "Nenhum item selecionado.".

## Edição na própria linha (`linha.js`)

A linha de leitura (`data-linha`) e, logo abaixo dela, a linha do formulário (`data-linha-form hidden`), com uma célula só ocupando a largura toda. O "Editar" é um **link** para a página de edição que já existe, e é isso que funciona sem JS. Com JS, ele troca as duas linhas.

```html
<tr data-linha>
  <td>{{ tema.nome }}</td>
  ...
  <td><div class="acoes-linha"><a href="{% url 'cadastros:editar_tema' tema.id %}" data-linha-editar>Editar</a></div></td>
</tr>
<tr data-linha-form hidden{% if tema.id == id_com_erro %} data-aberto{% endif %}>
  <td colspan="5">
    <form method="post" action="{% url 'cadastros:editar_tema' tema.id %}" class="form-linha">
      {% csrf_token %}
      <input type="hidden" name="next" value="{{ request.get_full_path }}">
      <label>Nome <input name="nome" value="{{ tema.nome }}" required></label>
      <div class="acoes">
        <button type="button" class="clara pequeno" data-linha-cancelar>Cancelar</button>
        <button type="submit" class="pequeno">Salvar</button>
      </div>
    </form>
  </td>
</tr>
```

- Uma linha aberta por vez. **Esc** ou "Cancelar" fecham e desfazem o que foi digitado.
- A view de edição, quando recebe `next` válido, redireciona para ele depois de salvar. Com erro, ela pode continuar mostrando a página de edição (o caminho sem JS). Se preferir reabrir a linha na lista, renderize a lista com `data-aberto` na linha do formulário.
- Dentro de um `<form data-lote>` não dá para ter este `<form>` (veja o aviso acima). Na tabela que tem lote **e** edição na linha, ponha os campos da linha com o atributo `form="f-tema-{{ id }}"` e o `<form id="f-tema-{{ id }}">` vazio **fora** da tabela.

## Ações da linha

Sempre visíveis (nada de aparecer só no hover), dentro de `<div class="acoes-linha">`, nesta ordem: **ação principal → secundárias → destrutiva por último**. Links com o texto do que fazem ("Editar", "Presença"), botões pequenos (`class="clara pequeno"`) e destrutivo com `class="perigo pequeno"`.

## Tela vazia (`core/vazio.html`)

Substitui o `<p class="clareira">`. Há dois casos, cada um com seu texto:

```django
{# Primeiro uso: convida a criar #}
{% include "core/vazio.html" with titulo="Nenhum formador cadastrado" texto="Cadastre quem dá as formações para poder escalar." acao_rotulo="Cadastrar formador" acao_dialogo="dlg-cad" %}

{# O filtro não achou nada: oferece limpar #}
{% include "core/vazio.html" with tipo="filtro" titulo="Nada encontrado com este filtro" acao_rotulo="Limpar filtro" acao_url=request.path %}
```

Parâmetros: `titulo` (obrigatório), `texto`, `icone` (id sem `i-`), `tipo` (`primeiro-uso` ou `filtro`), `acao_rotulo`, `acao_url` **ou** `acao_dialogo`.

## Testes em paralelo

Cada worktree roda os testes com o próprio banco de teste:

```powershell
$env:DB_TEST_NAME = "test_formatech_a"; ..\formatech\.venv\Scripts\python.exe manage.py test
```

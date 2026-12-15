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

## Linha que salva sozinha (`autosalvar.js`)

Regra: caixa de marcar que só existe para ser salva (sem outro campo junto esperando um "Salvar") salva sozinha. Usado em Nomes para GP e nas frentes e ministérios de Responsabilidades.

O `<form data-autosalvar id="f-...">` vazio fica fora da tabela e os campos apontam para ele com `form="f-..."`. Cada mudança (caixa no toque, texto ao sair do campo) envia o form inteiro com o cabeçalho `X-Autosalvar: 1`. A view testa `core.autosalvar.pedido_automatico(request)` e, se for, devolve `core.autosalvar.resposta(erro)` (`{"ok": ..., "erro": ...}`) em vez de `messages` + redirect. O resultado aparece em `<span data-autosalvar-status="f-..." role="status">`. Sem JS, o botão `data-autosalvar-botao` ("Salvar") envia o form normalmente; com JS ele some.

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

## Pinturas (`core/menu.py` + `base.html`)

O topo de todas as telas é o mesmo: o *São Jerônimo escrevendo* de Caravaggio (`santos/jeronimo.jpg`, faixa 2:1). Cada área do menu tem, ao fundo do conteúdo, a sua pintura (`SANTOS`), sem repetir; a subtela usa a da área acesa, e o crédito sai no rodapé. Para acrescentar uma: só domínio público, com autor e ano no crédito; gere o `fundo-<nome>.jpg` com menos cor, luz e contraste (a pintura é fundo, não protagonista), ponha em `core/static/core/santos/` e a linha em `SANTOS`.

## Arrastar (`arrastar.js`)

Arrastar é **reforço, nunca o único caminho**. Cada cartão já tem o seu jeito de mudar sem JS (um `<select>` com botão "Mover", ou a barra de lote). O script só liga quando a tela tem mouse (`pointer: fine`): no celular e em tela de toque ele não faz nada.

```html
<div data-arrastar>
  {# Form vazio, só com os campos que o JS preenche. Fica FORA do <form data-lote>. #}
  <form method="post" action="{% url 'responsabilidades:mover' %}" data-arrastar-form hidden>
    {% csrf_token %}
    <input type="hidden" name="ids">
    <input type="hidden" name="destino">
    <input type="hidden" name="next" value="{{ request.get_full_path }}">
  </form>

  <form method="post" data-lote>
    {% csrf_token %}
    <div class="quadro">
      <section class="quadro-coluna destaque" data-solta data-destino="nenhum" aria-labelledby="col-sem">
        <header><h3 id="col-sem">Sem responsável</h3><small>2 perseverantes</small></header>
        <ul class="quadro-lista">
          <li class="quadro-cartao cartao-arrastavel" data-arrastavel data-id="{{ p.id }}" data-origem="nenhum">
            <span class="alca" aria-hidden="true"><svg class="i"><use href="#i-arrastar"/></svg></span>
            <input type="checkbox" name="ids" value="{{ p.id }}" aria-label="Selecionar {{ p.nome }}">
            <span class="quadro-nome">{{ p.nome }}</span>
            {# O caminho sem JS e no toque: escolher e enviar #}
            <select name="formador_{{ p.id }}" aria-label="Responsável por {{ p.nome }}">...</select>
            {# name="mover" e não "ids": senão o botão leva junto todos os marcados do lote #}
            <button type="submit" class="clara pequeno" formaction="..." name="mover" value="{{ p.id }}">Mover</button>
          </li>
        </ul>
      </section>
      <section class="quadro-coluna" data-solta data-destino="{{ formador.id }}">...</section>
    </div>
    <div class="barra-lote" role="region" aria-label="Ações para os selecionados">...</div>
  </form>
</div>
```

| Atributo | Onde | Faz |
|---|---|---|
| `data-arrastar` | o container | limita o arrasto: o cartão só solta em áreas do mesmo container |
| `data-arrastar-form` | um `<form method="post">` dentro do container | é o que o JS envia; precisa dos campos ocultos `ids` e `destino` |
| `data-arrastavel` + `data-id` | o cartão | o que se arrasta e o id que vai em `ids` |
| `data-origem` | o cartão (opcional) | o `data-destino` da área onde ele já está; soltar nela não envia nada |
| `data-solta` + `data-destino` | a área de soltar | o valor que vai em `destino` |

- **Ao soltar** numa área válida, o JS põe **um campo `ids` por cartão** (como o lote) e envia o form. A view lê `request.POST.getlist("ids")` e `request.POST.get("destino")`, chama o serviço e devolve um **redirect** normal. A posição da rolagem fica no `sessionStorage` e volta depois do recarregamento.
- **Cartões marcados:** se o cartão arrastado está marcado num `<form data-lote>`, vão todos os marcados do container. Os que já estão na área de destino (`data-origem` igual) ficam de fora.
- **Menos de 5 px** é clique, não arrasto. Pressionar em `input`, `select`, `button`, `a` ou `label` dentro do cartão nunca começa um arrasto.
- **Esc** cancela. Perto da borda de cima ou de baixo da janela, a página rola sozinha.
- **Classes:** `.solta-alvo` na área sob o ponteiro, `.arrastando` nos cartões que estão indo, `.arrastar-fantasma` no cartão que acompanha o ponteiro (com `.arrastar-conta` quando vão vários). A alça `.alca` só aparece com mouse.
- **Quadro reutilizável:** `.quadro` (colunas lado a lado, empilhadas no celular), `.quadro-coluna` (com `.destaque` para a coluna especial), `.quadro-lista` e `.quadro-cartao`. O cartão marcado ganha destaque sozinho (CSS `:has`).

**Sem JS** (ou no toque): os cartões e as áreas são só HTML. Nada é arrastável e nada quebra; o `<select>` + "Mover" e a barra de lote fazem o trabalho.

**Validação na view:** `destino` vem do navegador, então a view confere que é um valor que a tela ofereceria (id de formador ativo, "nenhum" etc.) e ignora `ids` que não forem números, como no lote.

## Desfazer (`core/desfazer.py` + `core/desfazer.html`)

Depois de uma ação, a mensagem de sucesso aparece com o botão "Desfazer". O botão já vem no `base.html`: a tela não precisa incluir nada.

```python
from core import desfazer

# Na view que fez a ação (depois de gravar):
desfazer.oferecer(
    request,
    "3 perseverantes agora com Marina.",          # texto da mensagem
    reverse("responsabilidades:desfazer"),          # para onde o botão envia o POST
    {"anteriores": {"12": 4, "15": None}},          # JSON simples: o que a view de desfazer precisa
)
return redirect(...)

# Na view de desfazer (só POST, com a mesma permissão da ação):
@require_POST
def desfazer_responsaveis(request):
    dados = desfazer.consumir(request, request.POST.get("token"))
    if dados is None:
        messages.warning(request, "Não dá mais para desfazer.")
    else:
        servicos.restaurar_responsaveis(dados["anteriores"], hoje)   # o serviço faz o inverso
        messages.success(request, "Desfeito.")
    return redirect(...)  # o `next` validado, como no lote (veja abaixo)
```

- `oferecer(request, texto, url, dados)` guarda na sessão um registro com um **token novo**, o texto, a url e os dados, e registra `messages.success(texto)`. Devolve o token. Os `dados` precisam ser **JSON simples** (números, textos, listas, dicionários): datas viram texto ISO e as chaves de dicionário viram texto (`{12: 4}` volta como `{"12": 4}`). Se não forem JSON, dá erro já no `oferecer`.
- `consumir(request, token)` devolve os dados e **apaga o registro** (uso único). Devolve `None` se o token não existe, já foi usado ou tem **mais de 10 minutos**.
- O botão envia `token` e `next` (a página em que a mensagem apareceu). Valide o `next` com `url_has_allowed_host_and_scheme`, como no lote.
- **A regra de "ainda dá para desfazer"** (alguém mudou o registro depois?) é do serviço de cada módulo, não do `core.desfazer`.

**Sem JS:** é um `<form method="post">` comum, funciona igual. Se o registro expirou ou já foi usado, a mensagem aparece sem o botão.

## Ícones

Ficam em `core/templates/core/icones.html` e se usam pelo id: `<svg class="i" aria-hidden="true"><use href="#i-equipe"/></svg>`. Entre eles, `equipe` (frentes e responsabilidades), `desfazer` e `arrastar` (seis pontinhos, para a alça).

## Testes ao mesmo tempo

Duas execuções de `manage.py test` no mesmo Postgres apagam o banco de teste uma da outra. Dê a cada uma um nome próprio com `DB_TEST_NAME` (veja o `.env.example`).

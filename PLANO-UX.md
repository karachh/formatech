# Plano: melhorias de UX em sessões paralelas

Ordem: **Fase 0** (uma sessão) → **Faixas A, B e C** (três sessões ao mesmo tempo, uma worktree cada) → **Integração** (uma sessão).

## Por que dividir assim

- As três faixas mexem em **arquivos diferentes**. Quem é dono de cada arquivo está na tabela abaixo, e quem não é dono não edita.
- O que as faixas compartilham (atalhos, barra de lote, edição na linha, tela vazia) é feito **uma vez só, antes**, na Fase 0. Sem isso, cada sessão inventaria a própria versão.
- **Nenhuma faixa cria modelo nem migração.** Com isso não há conflito de migração, que é o pior tipo de conflito.

## Dono de cada arquivo

| Arquivo / pasta | Dono |
|---|---|
| `core/` (base.html, JS, `formatech.css` fora das seções das faixas, `vazio.html`), `config/settings.py` | Fase 0 |
| `cronograma/**`, `acesso/templates/acesso/_agenda.html` | Faixa A |
| `cadastros/**`, `acesso/templates/acesso/usuarios.html` | Faixa B |
| `presenca/**`, `relatorios/**`, `acesso/views.py`, `acesso/templates/acesso/home.html`, `core/menu.py` | Faixa C |
| `formatech.css` | cada faixa só escreve **na sua seção** (criada na Fase 0) |

## Decisões já tomadas (mude aqui antes de começar, se discordar)

1. **Sem htmx e sem framework.** Os comportamentos novos são JS pequeno, em arquivos de `core/static/core/`, no mesmo estilo do `dialogo.js`: a página funciona sem JS e o JS só melhora. Isso mantém "sem frontend em JavaScript" no sentido do AGENTS.md (nada de SPA nem de API).
2. **"Publicar" = exportar.** O sistema não tem estado de rascunho/publicado. A escala vai para o grupo pela tela de Exportação, então os "buracos" aparecem no topo do cronograma **e** na exportação, como aviso (RN001), sem bloquear.
3. **Listas por regra são fixas, definidas em código.** Não há construtor de regras feito pelo usuário (isso exigiria modelo). São calculadas na hora e não guardam nada (RN005/RN006).
4. **Banco de teste separado por sessão.** A Fase 0 faz o nome do banco de teste vir de `DB_TEST_NAME`. Sem isso, três `manage.py test` ao mesmo tempo no mesmo Postgres apagam o banco de teste uns dos outros.

## Antes de tudo (você)

O trabalho atual está **sem commit** na `deploy-vercel`. As worktrees nascem de um commit, então:

1. Commitar o estado atual (eu só faço commit se você pedir).
2. Rodar a Fase 0 numa branch `ux-base`, criada a partir desse commit.
3. Criar as worktrees a partir da `ux-base`:

```powershell
git worktree add ..\formatech-a -b ux-cronograma ux-base
git worktree add ..\formatech-b -b ux-cadastros  ux-base
git worktree add ..\formatech-c -b ux-presenca   ux-base
Copy-Item .env ..\formatech-a\ ; Copy-Item .env ..\formatech-b\ ; Copy-Item .env ..\formatech-c\
```

4. Abrir um Claude em cada pasta e colar o texto da faixa correspondente. A `.venv` fica só na pasta original, então use o Python dela: `..\formatech\.venv\Scripts\python.exe manage.py ...`.

---

## Fase 0: fundação (colar numa sessão, na branch `ux-base`)

```
Leia AGENTS.md e PLANO-UX.md. Você vai fazer só a Fase 0: a base comum que as Faixas A, B e C vão usar. Não aplique nada nas telas das faixas, só crie as peças e um exemplo de uso documentado.

1. config/settings.py: o nome do banco de teste vem da variável DB_TEST_NAME (DATABASES['default']['TEST']['NAME']), com o padrão do Django se ela não existir. Documente no .env.example sem ler o .env.

2. core/static/core/atalhos.js (incluir no base.html, com defer):
   - ignorar teclas quando o foco está em input/textarea/select ou contenteditable, e quando há modificador (Ctrl/Alt/Meta);
   - "n": clica no primeiro elemento [data-atalho="novo"] da página;
   - "/": foca o primeiro [data-atalho="busca"] (ou o primeiro campo do form.filtro);
   - "g" seguido de "i" (início), "c" (cronograma), "p" (perseverantes), "f" (frequência): navega pelos links do menu. Marque os itens em core/menu.py com uma chave de atalho e renderize data-atalho-ir no <a>; o formador só tem os destinos do menu dele;
   - "?": abre um <dialog> de ajuda com a lista de atalhos (criar em core/templates/core/atalhos.html, incluído no base.html). Coordenador e formador veem só os atalhos que valem para eles;
   - os botões mostram a tecla com <kbd> visível só para quem usa mouse e teclado (esconder em telas de toque).

3. core/static/core/lote.js: seleção em lote genérica para qualquer tabela.
   - Marcação: <form data-lote> envolvendo a tabela; checkbox name="ids" em cada linha; checkbox "selecionar todos" no cabeçalho com data-lote-todos; uma barra <div class="barra-lote" hidden> com a contagem ("3 selecionados") e os botões de ação (cada um com formaction próprio).
   - A barra só aparece com 1 ou mais selecionados. Esc limpa a seleção. Ação destrutiva usa data-confirmar="texto" e abre um <dialog> de confirmação (nunca window.confirm).
   - Sem JS: a barra fica sempre visível e os checkboxes continuam funcionando (o form é enviado normalmente).

4. core/static/core/linha.js: edição na própria linha.
   - Marcação: <tr data-linha> com as células de leitura; logo abaixo, <tr data-linha-form hidden> com um <form> que faz POST para a view de edição já existente e volta para a mesma URL (parâmetro next).
   - O botão "Editar" com data-linha-editar troca as duas linhas e foca o primeiro campo. Esc ou "Cancelar" volta. Sem JS, o link "Editar" continua indo para a página de edição.

5. core/templates/core/vazio.html: tela vazia reutilizável, usada com {% include "core/vazio.html" with titulo=... texto=... acao_url=... acao_rotulo=... icone=... %}. Dois tipos: primeiro uso (convida a criar) e filtro sem resultado (oferece limpar o filtro). Substitui o padrão atual <p class="clareira">, mas NÃO troque nas telas das faixas, só crie o componente.

6. CSS em core/static/core/formatech.css: estilos de .barra-lote, linha em edição, kbd, diálogo de atalhos, tela vazia e .acoes-linha sempre visível (sem esconder no hover). Depois crie no FIM do arquivo três seções vazias, separadas por umas 10 linhas de comentário entre elas para o git não misturar as mudanças:
   /* === FAIXA A: cronograma === */
   /* === FAIXA B: cadastros === */
   /* === FAIXA C: presença, listas e início === */

7. Escreva em core/README-componentes.md (curto) como usar cada peça, com um trecho de HTML de exemplo. As outras sessões vão ler esse arquivo.

8. Testes: core/tests para a configuração do banco de teste e para o include vazio.html renderizar. Rode check, test e makemigrations --check. Se tudo passar, faça um commit na branch ux-base (sem push, sem linha Co-Authored-By nem rodapé do Claude) e me mostre o resumo.
```

---

## Faixa A: cronograma (worktree `formatech-a`)

```
Leia AGENTS.md, PLANO-UX.md e core/README-componentes.md. Você é a Faixa A. Só edite os arquivos que a tabela "Dono de cada arquivo" dá para a Faixa A e a seção "FAIXA A" do formatech.css. Se precisar mexer em outro arquivo, pare e me pergunte. Não crie modelos nem migrações. Rode os testes com $env:DB_TEST_NAME="test_formatech_a".

Implemente no cronograma:

1. "Agendar formação" vira botão no cabeçalho + <dialog>, igual aos cadastros (veja cadastros/templates/cadastros/formadores.html). O botão tem data-atalho="novo". O diálogo reabre com data-aberto quando o form volta com erro.

2. Buracos antes de publicar: uma função em cronograma/services.py que devolve os buracos da turma (formação prevista sem formador, tema da apostila sem data, tema repetido na turma, formador com duas formações seguidas). Reaproveite classificar_cobertura e os avisos que já existem. É aviso, nunca bloqueio (RN001). Mostre no topo do cronograma (com link para resolver cada um) e no topo da tela de Exportação, antes do texto a copiar ("A escala tem 2 buracos: ..."). Se não houver nenhum, mostre uma linha discreta de "escala completa".

3. Os mesmos dados de vários jeitos: no cronograma, alternar entre "Lista" e "Calendário" pelo parâmetro ?visao= (preservando ?ciclo= e a ordenação). O calendário reaproveita calendario_do_mes e o markup de acesso/templates/acesso/_agenda.html. Se precisar, extraia a tabela do calendário para um include do cronograma e use o mesmo include nos dois lugares. Deixe espaço para uma terceira visão "Grade" no futuro (veja IDEIAS.md), mas não a implemente.

4. Criar direto no calendário: para o coordenador, cada dia do calendário (no cronograma e no início) tem um "+" que abre o diálogo de agendar com a data já preenchida. Sem JS, o "+" é um link para o cronograma com ?data=AAAA-MM-DD, que preenche o initial do form e abre o diálogo. O formador não vê o "+".

5. Tabela da lista:
   - ações da linha sempre visíveis (Editar, Presença, Escalar/Trocar);
   - edição na própria linha (linha.js) para data, tema e descrição, chamando o serviço editar_formacao que já existe;
   - seleção em lote (lote.js) com as ações "Marcar como realizada" e "Marcar como cancelada" (cancelar pede confirmação). Isso troca o select + botão "Atualizar situação" de cada linha. Crie uma view de POST em lote que chama alterar_situacao para cada id dentro de transaction.atomic() (NFR001) e devolve um resumo na messages.

6. Telas vazias (core/vazio.html) em: cronograma (primeiro uso: "Agendar a primeira formação"; sem turma: "Escolha uma turma"), cobertura, carga, histórico, exportação e meu_cronograma.

7. Testes em cronograma/tests: buracos (cada tipo e o caso sem buraco), troca de visão, ?data= preenchendo o form, ação em lote (incluindo id inexistente e permissão: formador não pode), edição na linha voltando para a URL certa. Rode check, test e makemigrations --check --dry-run. Se tudo passar, faça um commit na sua branch (sem push, sem linha Co-Authored-By nem rodapé do Claude) e me mostre o resumo.
```

---

## Faixa B: cadastros (worktree `formatech-b`)

```
Leia AGENTS.md, PLANO-UX.md e core/README-componentes.md. Você é a Faixa B. Só edite os arquivos que a tabela "Dono de cada arquivo" dá para a Faixa B e a seção "FAIXA B" do formatech.css. Se precisar mexer em outro arquivo, pare e me pergunte. Não crie modelos nem migrações. Rode os testes com $env:DB_TEST_NAME="test_formatech_b".

Implemente nas telas de cadastros (turmas, perseverantes, nomes para GP, formadores, temas) e em acesso/templates/acesso/usuarios.html:

1. O botão de cadastrar de cada tela ganha data-atalho="novo". O filtro ou busca, se houver, ganha data-atalho="busca".

2. Ações da linha sempre visíveis e no mesmo padrão em todas as tabelas (.acoes-linha da Fase 0): mesma ordem, mesmos rótulos, ação destrutiva por último.

3. Edição na própria linha (linha.js) onde a edição é curta: temas (nome e ordem) e formadores (nome, FF1, FF2). Perseverante e turma continuam na página de edição. Use os serviços de edição que já existem; não decida regra na view.

4. Seleção em lote (lote.js):
   - formadores e perseverantes: "Inativar selecionados" (com confirmação);
   - nomes para GP: a ação em lote que fizer sentido no modelo Indicado. Leia o modelo antes; se nenhuma fizer sentido, não invente.
   A view de lote chama o serviço para cada id dentro de transaction.atomic() (NFR001) e devolve um resumo na messages ("3 formadores inativados").

5. Telas vazias (core/vazio.html) em todas essas listas: primeiro uso ("Cadastre o primeiro formador") e filtro sem resultado ("Nenhum resultado para este filtro · Limpar filtro").

6. Testes em cadastros/tests: lote (incluindo id inexistente, lista vazia e permissão: formador não pode), edição na linha voltando para a lista, vazio nos dois tipos. Rode check, test e makemigrations --check --dry-run. Se tudo passar, faça um commit na sua branch (sem push, sem linha Co-Authored-By nem rodapé do Claude) e me mostre o resumo.
```

---

## Faixa C: presença, listas e início (worktree `formatech-c`)

```
Leia AGENTS.md, PLANO-UX.md e core/README-componentes.md. Você é a Faixa C. Só edite os arquivos que a tabela "Dono de cada arquivo" dá para a Faixa C e a seção "FAIXA C" do formatech.css. Se precisar mexer em outro arquivo, pare e me pergunte. Para dados de outros módulos, use as funções públicas dos services.py deles; se faltar alguma em cronograma ou cadastros, me pergunte antes de criar. Não crie modelos nem migrações. Rode os testes com $env:DB_TEST_NAME="test_formatech_c".

1. Presença ("todos começam como presentes"): o padrão já existe em presenca/lancar_presenca. Complete:
   - botões "Marcar todos presentes" e "Limpar marcações" no topo da lista;
   - resumo ao vivo acima do botão de gravar ("18 presentes · 2 ausentes · 1 justificado"), calculado em JS a partir dos selects e com texto sem JS;
   - depois de gravar, mensagem com o mesmo resumo (messages), calculado no serviço.

2. Listas por regra: nova tela "Listas" (relatorios), no grupo "Consultas e saídas" do menu do coordenador. São listas fixas, calculadas na hora, sem guardar nada (RN005/RN006), na turma escolhida (padrão: a turma atual):
   - perseverantes com 2 ou mais faltas seguidas não justificadas (nas últimas formações realizadas);
   - perseverantes com frequência abaixo de 75%;
   - formadores ativos que ainda não deram formação nesta turma;
   - formações realizadas sem presença lançada.
   Cada lista mostra a contagem, a regra em uma frase e as pessoas, com link para a ação (lançar presença, ver perseverante). A regra de "faltas seguidas" fica em presenca/services.py e é testada sem banco (NFM001), recebendo listas simples.

3. Início, "precisa de atenção" (item 7): a seção "Pendências" do início do coordenador passa a ser o resumo das listas acima, com contagem e link para cada uma, mais as pendências que já existem (sem formador, sem presença). Itens com zero não aparecem; se tudo for zero, uma linha de "nada pendente". Para o formador: a próxima formação dele e as trocas que o envolvem. Mexa em relatorios/services.py (painel_do_coordenador / painel_do_formador) e em acesso/templates/acesso/home.html. Não mexa em acesso/templates/acesso/_agenda.html (é da Faixa A).

4. Atalhos: botões principais com data-atalho="novo" ou "busca" onde houver. Ações da linha visíveis na frequência.

5. Telas vazias (core/vazio.html) em: lançar presença, frequência, listas (cada lista vazia diz "Ninguém nesta lista"), relatório de fechamento e início.

6. Testes em presenca/tests e relatorios (crie relatorios/tests): faltas seguidas (sem banco), cada lista, resumo da presença, início escondendo itens zerados, permissão (formador não vê Listas). Rode check, test e makemigrations --check --dry-run. Se tudo passar, faça um commit na sua branch (sem push, sem linha Co-Authored-By nem rodapé do Claude) e me mostre o resumo.
```

---

## Integração (colar nesta sessão ou numa nova, na `ux-base`)

```
As faixas A, B e C terminaram nas branches ux-cronograma, ux-cadastros e ux-presenca (worktrees ../formatech-a, -b, -c). Para cada uma, nesta ordem: revisar o diff contra a ux-base, conferir que só arquivos da faixa foram tocados (tabela do PLANO-UX.md), fazer o merge na ux-base, resolver os conflitos (devem ser só no formatech.css) e rodar check, test e makemigrations --check antes da próxima. No fim, abrir o app e conferir no navegador: atalhos (n, /, g+letra, ?), barra de lote aparecendo só com seleção, edição na linha, "+" no calendário, buracos no cronograma e na exportação, Listas e o início. Não faça push.
```

# Plano: responsabilidades (frentes e acompanhamento) + melhorias de interação

Sempre utilize a skill /code nas implementações  
  
Ordem: **Fase 0** (2 terminais ao mesmo tempo) → **Fase 1** (6 terminais ao mesmo tempo) → **Integração** (uma sessão).

São **8 terminais de trabalho** no total. Cada um tem uma worktree e uma branch próprias.


| #   | Terminal             | Fase | Branch              | Faz                                                                                              |
| --- | -------------------- | ---- | ------------------- | ------------------------------------------------------------------------------------------------ |
| T1  | modelo               | 0    | `resp-modelo`       | app `responsabilidades`: modelos, migração, repositório, serviços, testes, dados de demonstração |
| T2  | componentes          | 0    | `resp-componentes`  | JS de arrastar, componente "desfazer", ícones, seções do CSS                                     |
| T3  | distribuição         | 1    | `resp-distribuicao` | tela nova do coordenador (frentes e perseverantes)                                               |
| T4  | início e listas      | 1    | `resp-inicio`       | início do coordenador e do formador, listas, relatório de fechamento                             |
| T5  | cadastros e presença | 1    | `resp-cadastros`    | colunas e filtros de responsável em formadores, perseverantes e frequência                       |
| T6  | grade                | 1    | `resp-grade`        | visão Grade do cronograma e arrastar formador para uma data                                      |
| T7  | selos e desfazer     | 1    | `resp-selos`        | selos de aviso no seletor de formador e "desfazer" no cronograma                                 |
| T8  | documentação         | 1    | `resp-docs`         | README, AGENTS, PRODUCT e IDEIAS                                                                 |


## Decisões já tomadas

1. **Frentes iniciais:** Perseverança, Formação de servos, Formação integral, Consagração à Nossa Senhora, Ruah. O coordenador pode cadastrar mais depois, pela tela.
2. **Frente × formador é muitos-para-muitos.** Um formador pode ter várias frentes e uma frente pode ter vários formadores. **Sem líder e sem apoio**: todos são iguais.
3. **A divisão é refeita a cada turma (ciclo).** Frente por formador vale para uma turma.
4. **Perseverante tem no máximo um responsável aberto por vez.** Trocar o responsável fecha o acompanhamento anterior e abre outro (RN007: fato, não sobrescrita).
5. **Sem mínimo nem máximo de perseverantes por formador** (pode ser só um, ou nenhum). A carga aparece como número, sem aviso de desequilíbrio. **Isso muda o que eu propus antes:** o aviso de "menos de 2" saiu.
6. **O formador só acompanha:** vê as frentes e os perseverantes dele, não edita nada. Ele já via todos os perseverantes e continua vendo.
7. **Turma encerrada é só consulta** na tela de distribuição (mesma ideia das datas congeladas do ciclo encerrado). Mude aqui antes de começar, se discordar.
8. **Arrastar só em quem tem mouse.** Em tela de toque (celular) vale o seletor e a barra de lote, que são a base de tudo. Arrastar é só um reforço (a página funciona sem JS e sem arrastar).
9. **Sem framework e sem biblioteca de arrastar.** JS pequeno em `core/static/core/`, no estilo de `lote.js` e `linha.js`.
10. **Códigos novos nos comentários e testes:**
    - **RN009:** um perseverante tem no máximo um responsável aberto (restrição no banco).
    - **RN010:** avisos de distribuição (sem responsável, formador sem frente etc.) são aviso, nunca bloqueio. É a RN001 aplicada a este módulo.

## Contrato do app `responsabilidades` (T1 implementa, os outros usam)

Os terminais da Fase 1 só chamam o que está em `responsabilidades/services.py`. Nunca o repositório nem o ORM.

### Modelos (todos herdam de `RegistroBase`, RN008)


| Modelo             | Campos                                                                             | Restrições                                                                                                            |
| ------------------ | ---------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| `Frente`           | `nome` (100), `descricao` (200, opcional), `ativa` (padrão `True`)                 | `UniqueConstraint(Lower("nome"))` com mensagem amigável                                                               |
| `AtribuicaoFrente` | `formador` (PROTECT), `frente` (PROTECT), `ciclo` (CASCADE)                        | único por (formador, frente, ciclo)                                                                                   |
| `Acompanhamento`   | `perseverante` (CASCADE, NFC002), `formador` (PROTECT), `inicio`, `fim` (opcional) | `CHECK`: `fim` vazio ou `fim >= inicio`; `UniqueConstraint(perseverante)` com `condition=Q(fim__isnull=True)` (RN009) |


Nada de contador nem campo de total (RN005/RN006).

### Serviços públicos (`responsabilidades/services.py`)

Frentes:

- `listar_frentes(incluir_inativas=False)`, `buscar_frente(frente_id)`
- `cadastrar_frente(nome, descricao="")`, `editar_frente(frente_id, nome, descricao="")`
- `inativar_frente(frente_id)`, `reativar_frente(frente_id)`

Frentes de cada formador (por turma):

- `definir_frentes_do_formador(formador_id, ciclo_id, frente_ids)` troca o conjunto inteiro, dentro de `transaction.atomic()` (NFR001)
- `frentes_do_formador(formador_id, ciclo_id)` → `[Frente]`
- `formadores_da_frente(frente_id, ciclo_id)` → `[Formador]`
- `frentes_por_formador(ciclo_id)` → `{formador_id: [Frente]}` (para tabelas, sem N+1)

Responsável de cada perseverante:

- `atribuir_perseverantes(formador_id, perseverante_ids, hoje)` → `Resultado(atribuidos, sem_mudanca, anteriores)`
  - tudo em `transaction.atomic()` (NFR001);
  - se o perseverante já tem esse responsável, não muda nada;
  - senão fecha o acompanhamento aberto (`fim = hoje`) e abre outro (`inicio = hoje`);
  - `anteriores` é `{perseverante_id: formador_id ou None}`, para o "desfazer".
- `remover_responsavel(perseverante_ids, hoje)` → `Resultado`
- `restaurar_responsaveis(anteriores, hoje)` aplica um `anteriores` de volta (é o desfazer)
- `responsavel_do_perseverante(perseverante_id)` → `Formador` ou `None`
- `responsaveis_dos_perseverantes(ciclo_id)` → `{perseverante_id: Formador}` (para tabelas, sem N+1)
- `perseverantes_do_formador(formador_id, ciclo_id)` → `[Perseverante]` (só ativos)
- `historico_do_perseverante(perseverante_id)` → `[Acompanhamento]`, do mais recente ao mais antigo

Visão geral:

- `distribuicao_do_ciclo(ciclo_id, hoje)` → dicionário com:
  - `ciclo` e `editavel` (falso se a turma estiver encerrada);
  - `formadores`: `[{formador, frentes, perseverantes, carga}]`, com os ativos e os inativos que ainda têm perseverantes;
  - `sem_responsavel`: `[Perseverante]` ativos;
  - `sem_frente`: `[Formador]` ativos;
  - `frentes`: `[{frente, formadores}]`, com as ativas;
  - `avisos`: `[Aviso]`.
- `Aviso` tem `tipo`, `texto` e `alvo` (o objeto de que se fala). Tipos: `perseverante_sem_responsavel`, `formador_sem_frente`, `frente_sem_formador`, `formador_inativo_com_perseverantes`. Todos são RN010.

As regras (quem é aviso, quando o responsável muda) ficam em funções que **recebem listas simples** e rodam sem banco (NFM001).

### Dados de demonstração

- Comando `carregar_frentes` (como o `carregar_temas`): cria as 5 frentes, e é seguro rodar de novo.
- O `popular_demo` chama o `carregar_frentes` e distribui as frentes e os perseverantes entre os formadores da demonstração (uns sem responsável, de propósito, para a tela ter o que mostrar).

## Dono de cada arquivo

Quem não é dono **não edita**. Se precisar, pare e pergunte.


| Arquivo / pasta                                                                                                                                                                                              | Dono                                                    |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------- |
| `responsabilidades/` (modelos, migração, repositório, serviços, comando, testes), `config/settings.py` (só `INSTALLED_APPS`), `config/urls.py` (só um `include`), `core/management/commands/popular_demo.py` | T1                                                      |
| `responsabilidades/urls.py` e `views.py`                                                                                                                                                                     | T1 cria vazios; **T3 é dono depois**                    |
| `core/static/core/` (JS novos), `core/templates/core/` (incluindo `icones.html` e `base.html`), `core/README-componentes.md`, `core/desfazer.py`, `core/tests/`                                              | T2                                                      |
| `formatech.css`                                                                                                                                                                                              | T2 cria as seções; depois cada um escreve **só na sua** |
| `responsabilidades/` (views, urls, forms, templates), `core/menu.py`                                                                                                                                         | T3                                                      |
| `relatorios/**`, `acesso/views.py`, `acesso/templates/acesso/home.html`                                                                                                                                      | T4                                                      |
| `cadastros/**` (exceto `services.py` e `repositories.py`, que só mudam se for indispensável), `presenca/**`, `acesso/templates/acesso/usuarios.html`                                                         | T5                                                      |
| `cronograma/**` e `acesso/templates/acesso/_agenda.html`, na parte da **Grade**                                                                                                                              | T6                                                      |
| `cronograma/**`, na parte dos **seletores de formador e do desfazer**                                                                                                                                        | T7                                                      |
| `README.md`, `AGENTS.md`, `PRODUCT.md`, `IDEIAS.md`, `PLANO-*.md`                                                                                                                                            | T8                                                      |
| `TESTAR.md`                                                                                                                                                                                                  | cada terminal escreve **só na sua seção**               |


**T6 e T7 mexem na mesma pasta.** Para não conflitar, cada um põe o código novo em **arquivos novos**: T6 em `cronograma/grade.py` e `cronograma/templates/cronograma/_grade.html`; T7 em `cronograma/selos.py` e `cronograma/desfazer.py`. Nos arquivos que os dois tocam (`views.py`, `urls.py`, `services.py`), cada um faz só o mínimo para ligar o seu arquivo novo, em trechos diferentes. Os conflitos que sobrarem são resolvidos na integração.

Cada seção do CSS começa com um comentário `/* === ... === */` e tem umas 10 linhas de folga em relação às outras, para o git não misturar as mudanças.

## Passo zero (você, uma vez)

Os terminais leem este arquivo, e a worktree nasce de um commit. Então:

1. Peça para mim "commite o plano" **ou** rode:

```powershell
git switch -c resp-base
git add PLANO-RESPONSABILIDADES.md
git commit -m "plano: responsabilidades (frentes e acompanhamento)"
```

2. Crie as worktrees da Fase 0 a partir da `resp-base`:

```powershell
git worktree add ..\formatech-t1 -b resp-modelo resp-base
git worktree add ..\formatech-t2 -b resp-componentes resp-base
Copy-Item .env ..\formatech-t1\ ; Copy-Item .env ..\formatech-t2\
```

3. Abra um Claude em cada pasta e cole o texto do terminal correspondente. A `.venv` fica só na pasta original, então use o Python dela: `..\formatech\.venv\Scripts\python.exe manage.py ...`.

**Banco de teste:** cada terminal roda os testes com o próprio `DB_TEST_NAME` (está no texto de cada um). Sem isso, dois `manage.py test` ao mesmo tempo apagam o banco de teste um do outro.

**Banco de demonstração:** os terminais **não** rodam `migrate` no `formatech_demo`. Quem faz isso é você, uma vez, depois da Fase 0 (veja "Entre as fases").

---

## Fase 0

### T1: modelo (pasta `formatech-t1`, branch `resp-modelo`)

```
Leia AGENTS.md e PLANO-RESPONSABILIDADES.md (seções "Decisões já tomadas", "Contrato" e "Dono de cada arquivo"). Você é o T1. Só edite os arquivos que a tabela dá para o T1. Rode os testes com $env:DB_TEST_NAME="test_formatech_t1".

Crie o app novo `responsabilidades` exatamente como o contrato descreve:

1. Estrutura igual à dos outros apps de domínio: models.py, repositories.py, services.py, apps.py, tests/. Crie também urls.py (app_name = "responsabilidades", urlpatterns vazio) e views.py (vazio): o T3 vai preenchê-los depois. Registre o app em INSTALLED_APPS e faça config/urls.py incluir responsabilidades.urls, como os outros apps.

2. models.py: Frente, AtribuicaoFrente e Acompanhamento, com os campos e as restrições da tabela do contrato, todas em Meta.constraints, com nomes e mensagens em português. Os comentários citam RN008, RN009 e NFC002 onde se aplicam. Importe Ciclo, Formador e Perseverante de cadastros.models (modelo pode referenciar modelo; o serviço é que não pode ir ao repositório de outro módulo).

3. Rode `makemigrations responsabilidades`, LEIA o arquivo gerado e confira que as restrições (a de unicidade com condition e o CHECK) estão nele.

4. repositories.py: o ÚNICO lugar com ORM. Funções pequenas, sem regra. Para os dados de cadastros (formadores, perseverantes, ciclo) use cadastros.services, nunca cadastros.repositories.

5. services.py: todas as funções do contrato, com os nomes e as assinaturas dele. Regras:
   - sem request e sem ORM; sem full_clean() (NFM001: quem garante a restrição é o banco; traduza IntegrityError/ValidationError numa mensagem amigável quando precisar);
   - gravações em lote dentro de transaction.atomic() (NFR001);
   - a lógica de "quais avisos existem" e "o que muda ao atribuir" em funções que recebem LISTAS SIMPLES e rodam sem banco (NFM001);
   - atribuir_perseverantes: o mesmo responsável não muda nada; senão fecha o aberto com fim=hoje e abre outro com inicio=hoje; devolve `anteriores` para o desfazer; perseverante inativo ou de outra turma é erro;
   - turma encerrada: atribuir, remover e definir frentes recusam (levante ValidationError com mensagem clara); as consultas continuam funcionando;
   - os avisos são RN010: nunca viram exceção.

6. Comando de gerenciamento `carregar_frentes` (em responsabilidades/management/commands/, no estilo do cadastros/management/commands/carregar_temas.py): cria as 5 frentes do plano, e rodar de novo não duplica.

7. core/management/commands/popular_demo.py: chame o carregar_frentes e, no fim, distribua as frentes e os perseverantes entre os formadores da demonstração usando os serviços (cada formador com 1 ou 2 frentes, cada frente com 1 ou 2 formadores; deixe 2 perseverantes sem responsável e 1 formador sem frente, de propósito). Mantenha o comando recusando banco que já tenha dados, como hoje.

8. Testes em responsabilidades/tests/ (arquivos separados por assunto, como nos outros apps): regras sem banco; as restrições do banco (único por (formador, frente, ciclo), um acompanhamento aberto por perseverante, CHECK do fim); atribuir/remover/restaurar; histórico; turma encerrada; excluir_perseverante de cadastros apaga os acompanhamentos (NFC002); popular_demo cria a distribuição.

9. Rode check, test e makemigrations --check --dry-run. Se tudo passar, faça um commit na sua branch (este texto é o pedido explícito de commit; sem push, sem linha Co-Authored-By nem rodapé do Claude) e me mostre o resumo, incluindo a lista final de funções públicas do services.py.
```

### T2: componentes (pasta `formatech-t2`, branch `resp-componentes`)

```
Leia AGENTS.md, PLANO-RESPONSABILIDADES.md e core/README-componentes.md. Você é o T2. Só edite os arquivos que a tabela dá para o T2. Não mexa em core/menu.py nem em core/management. Não crie modelos nem migrações. Rode os testes com $env:DB_TEST_NAME="test_formatech_t2".

Crie as peças compartilhadas que os terminais da Fase 1 vão usar. A página tem que funcionar sem JS: o JS só melhora.

1. core/static/core/arrastar.js (incluir no base.html com defer): arrastar cartões entre áreas, com Pointer Events (não use a API de drag-and-drop do HTML5).
   - Marcação: um container [data-arrastar] com um <form data-arrastar-form method="post" action="..."> dentro, com csrf_token e dois campos ocultos: "ids" e "destino". Cartões [data-arrastavel][data-id="..."] e áreas de soltar [data-solta][data-destino="..."]. Um cartão pode ter data-origem para não soltar na própria área.
   - Só liga quando a tela tem mouse (@media (pointer: fine) via matchMedia). Em tela de toque não faz nada: os seletores e o lote continuam sendo o jeito de mover.
   - Ao soltar numa área válida: preenche "ids" e "destino" e envia o form. A resposta é um redirect normal; guarde a posição da rolagem em sessionStorage e restaure depois do reload.
   - Durante o arrasto: o cartão "fantasma" acompanha o ponteiro, a área sob o ponteiro ganha a classe .solta-alvo, Esc cancela, e arrasto de menos de 5 px conta como clique (não como arrasto). Quando houver cartões marcados num form de lote ([data-lote]), arrastar um cartão marcado arrasta todos os marcados.
   - Sem JS os cartões e áreas são só HTML: nada quebra.

2. core/desfazer.py + include core/templates/core/desfazer.html: o "desfazer" depois de uma ação.
   - desfazer.oferecer(request, texto, url, dados) guarda em request.session um registro com um token novo, o texto, a url (para onde o botão envia) e os dados (JSON simples), e também registra uma mensagem (messages) para a tela exibir.
   - desfazer.consumir(request, token) devolve os dados e APAGA o registro (uso único); devolve None se o token não existe ou já foi usado; registros com mais de 10 minutos expiram.
   - O base.html mostra o botão "Desfazer" junto da mensagem: um <form method="post"> com csrf_token e o token, enviado para a url guardada. A view de destino (de cada módulo) chama consumir() e faz o inverso.
   - Teste sem banco o que for possível (expiração, uso único, token inválido).

3. Ícones novos em core/templates/core/icones.html: "equipe" (frentes e distribuição), "desfazer" e "arrastar" (seis pontinhos), no mesmo estilo dos outros.

4. CSS em core/static/core/formatech.css: estilos de .cartao-arrastavel (cursor, alça), .solta-alvo, o fantasma do arrasto, o botão de desfazer na mensagem e uma coluna de quadro (.quadro, .quadro-coluna, .quadro-cartao) reutilizável. Depois crie no FIM do arquivo as seções abaixo, separadas por umas 10 linhas de comentário entre elas:
   /* === T3: distribuição === */
   /* === T4: início e listas === */
   /* === T5: cadastros e presença === */
   /* === T6: grade === */
   /* === T7: selos e desfazer === */

5. Documente tudo em core/README-componentes.md (seções novas "Arrastar" e "Desfazer", com trecho de HTML de exemplo e o que acontece sem JS). Os outros terminais vão ler esse arquivo.

6. Testes em core/tests/ para o desfazer e para o include renderizar. Rode check, test e makemigrations --check --dry-run. Se tudo passar, faça um commit na sua branch (este texto é o pedido explícito de commit; sem push, sem linha Co-Authored-By nem rodapé do Claude) e me mostre o resumo.
```

---

## Entre as fases (você, uma vez)

Quando T1 e T2 terminarem, **eu faço a integração da Fase 0** (ou você, com os comandos abaixo) e as worktrees da Fase 1 nascem da `resp-base` já com os dois:

```powershell
git switch resp-base
git merge resp-modelo
git merge resp-componentes
# depois de conferir check, test e makemigrations --check:
$env:DB_NAME="formatech_demo"; ..\formatech\.venv\Scripts\python.exe manage.py migrate
$env:DB_NAME="formatech_demo"; ..\formatech\.venv\Scripts\python.exe manage.py carregar_frentes
Remove-Item Env:DB_NAME

git worktree add ..\formatech-t3 -b resp-distribuicao resp-base
git worktree add ..\formatech-t4 -b resp-inicio resp-base
git worktree add ..\formatech-t5 -b resp-cadastros resp-base
git worktree add ..\formatech-t6 -b resp-grade resp-base
git worktree add ..\formatech-t7 -b resp-selos resp-base
git worktree add ..\formatech-t8 -b resp-docs resp-base
foreach ($n in 3..8) { Copy-Item .env ..\formatech-t$n\ }
```

O banco de demonstração antigo (`formatech_demo`) não tem a distribuição: o `popular_demo` recusa banco com dados. Para ver as telas com dados, crie outro banco de demonstração (veja o README) ou me peça para fazer isso.

Para **ver a tela rodando**, cada terminal usa uma porta diferente (T3 = 8003, T4 = 8004 e assim por diante) e o mesmo banco de demonstração, sem rodar `migrate`.

---

## Fase 1 (os seis ao mesmo tempo)

### T3: tela de distribuição (pasta `formatech-t3`, branch `resp-distribuicao`)

```
Leia AGENTS.md, PLANO-RESPONSABILIDADES.md e core/README-componentes.md. Você é o T3. Só edite os arquivos que a tabela dá para o T3 e a seção "T3" do formatech.css. Use só as funções públicas de responsabilidades/services.py e de cadastros.services. Não crie modelos nem migrações. Rode os testes com $env:DB_TEST_NAME="test_formatech_t3" e veja a tela na porta 8003.

Crie a tela "Distribuição", só para o coordenador (@coordenador_required), em /distribuicao/. Menu: item "Distribuição" no grupo "Cadastros" de core/menu.py, depois de "Formadores", com o ícone "equipe".

1. Estrutura: o filtro de turma (?ciclo=, como no cronograma, padrão a turma atual) e duas abas pelo parâmetro ?aba= : "perseverantes" (padrão) e "frentes". Os avisos de distribuição (RN010) ficam no topo, com link para resolver. Se não houver aviso, uma linha discreta de "tudo distribuído". Turma encerrada: tudo só consulta, sem formulários, com uma frase dizendo por quê.

2. Aba "Perseverantes": um quadro com uma coluna "Sem responsável" (primeira, destacada) e uma coluna por formador, cada uma mostrando a carga ("4 perseverantes"). Cada perseverante é um cartão.
   - Base, funciona sem JS e em tela de toque: cada cartão tem um <select> "Responsável" e um botão "Mover" (POST que chama atribuir_perseverantes ou remover_responsavel); cada cartão tem uma caixa de seleção e há uma barra de lote (lote.js) com "Atribuir a [formador]" e "Remover responsável".
   - Reforço com mouse: arrastar.js, soltando o cartão (ou os marcados) na coluna do formador ou em "Sem responsável".
   - Depois de cada gravação: redirect com mensagem de resumo ("3 perseverantes agora com Marina") e o botão Desfazer (core.desfazer.oferecer, com os `anteriores` do resultado) chamando uma view que usa restaurar_responsaveis.
   - A gravação em lote é um serviço só (NFR001); a view não decide regra.

3. Aba "Frentes": uma tabela com os formadores nas linhas e as frentes ativas nas colunas, com caixas de marcar (muitos-para-muitos, sem líder nem apoio). "Salvar" grava a linha do formador com definir_frentes_do_formador (edição na própria linha, como no cadastro de formadores). Abaixo, a lista das frentes com "Cadastrar frente" (diálogo, atalho N), editar e inativar/reativar (serviços de frente). Coluna extra com a contagem de formadores de cada frente.

4. Telas vazias com core/vazio.html (sem perseverantes, sem formadores, sem frentes). Atalho "g" + "d" para a tela: adicione em core/menu.py.

5. Mobile: as colunas do quadro viram uma lista por formador, empilhada. Teste a largura de 360 px.

6. Testes em responsabilidades/tests/test_telas.py: permissão (formador não acessa; sem login vai para o login), atribuir e remover pela tela, lote, desfazer (uso único e expirado), turma encerrada sem formulário e POST recusado, cadastro/edição de frente, aba de frentes gravando, filtros de turma. Rode check, test e makemigrations --check --dry-run. Se tudo passar, escreva a sua parte em TESTAR.md (só na seção do T3, em texto simples e curto: o que foi adicionado, onde ver e com qual login, o que deve acontecer e o que não deve; no máximo 10 linhas), depois faça um commit na sua branch (este texto é o pedido explícito de commit; sem push, sem linha Co-Authored-By nem rodapé do Claude) e me mostre o resumo.
```

### T4: início, listas e fechamento (pasta `formatech-t4`, branch `resp-inicio`)

```
Leia AGENTS.md, PLANO-RESPONSABILIDADES.md e core/README-componentes.md. Você é o T4. Só edite os arquivos que a tabela dá para o T4 e a seção "T4" do formatech.css. Use só as funções públicas de responsabilidades/services.py. Não crie modelos nem migrações. Rode os testes com $env:DB_TEST_NAME="test_formatech_t4" e veja a tela na porta 8004.

1. Início do coordenador (relatorios/services.py, acesso/views.py, acesso/templates/acesso/home.html): na seção "precisa de atenção", acrescente "perseverantes sem responsável" e "formadores sem frente", cada um com a contagem e o link para a tela de Distribuição (rota responsabilidades:distribuicao, com a aba certa). Itens com zero não aparecem; se tudo for zero, a linha de "nada pendente" continua. Use distribuicao_do_ciclo.

2. Início do formador: dois blocos novos, "Minhas frentes" (as frentes da turma atual) e "Meus perseverantes" (nome, frequência e faltas seguidas de cada um, com link para a frequência). Reaproveite os cálculos de frequência e de faltas seguidas que já existem em presenca/services.py. Só leitura. Formador sem login vinculado ou sem nada atribuído: mensagem curta (core/vazio.html).

3. Listas por regra (relatorios): 
   - nova lista "Perseverantes sem responsável";
   - nas listas "faltas seguidas" e "frequência baixa", uma coluna "Responsável" (use responsaveis_dos_perseverantes, sem consulta por linha);
   - para o formador, as listas de perseverantes ganham o filtro "só os meus".
   As regras novas ficam no serviço, recebendo listas simples, e são testadas sem banco (NFM001).

4. Relatório de fechamento (Excel e PDF): uma seção nova "Distribuição da turma" com as frentes e os formadores de cada uma, e a lista de perseverantes com o responsável. Leia relatorios/ para ver como as exportações são montadas (Template Method) e siga o mesmo padrão.

5. Telas vazias com core/vazio.html onde faltarem.

6. Testes em relatorios/tests: início do coordenador (itens zerados escondidos), início do formador (com e sem atribuição), as listas novas e as colunas, o filtro "só os meus", o fechamento com a seção nova. Rode check, test e makemigrations --check --dry-run. Se tudo passar, escreva a sua parte em TESTAR.md (só na seção do T4, em texto simples e curto: o que foi adicionado, onde ver e com qual login, o que deve acontecer e o que não deve; no máximo 10 linhas), depois faça um commit na sua branch (este texto é o pedido explícito de commit; sem push, sem linha Co-Authored-By nem rodapé do Claude) e me mostre o resumo.
```

### T5: cadastros e presença (pasta `formatech-t5`, branch `resp-cadastros`)

```
Leia AGENTS.md, PLANO-RESPONSABILIDADES.md e core/README-componentes.md. Você é o T5. Só edite os arquivos que a tabela dá para o T5 e a seção "T5" do formatech.css. Use só as funções públicas de responsabilidades/services.py nas views; cadastros/services.py e cadastros/repositories.py NÃO podem importar responsabilidades (senão há importação circular: responsabilidades já usa cadastros). Não crie modelos nem migrações. Rode os testes com $env:DB_TEST_NAME="test_formatech_t5" e veja a tela na porta 8005.

1. Lista de formadores: colunas "Frentes" (nomes, no máximo 3 e "+N") e "Perseverantes" (quantidade, calculada), ordenáveis como as outras. Os dados vêm de frentes_por_formador e de distribuicao_do_ciclo, buscados uma vez só (sem consulta por linha). A tela de edição do formador mostra as frentes dele só para leitura, com link para a Distribuição (só o coordenador vê o link).

2. Inativar formador (um ou em lote): se ele tem perseverantes, o diálogo de confirmação avisa ("Marina acompanha 3 perseverantes; eles ficam sem responsável até você redistribuir"). É aviso, não bloqueio (RN010). Use o texto de data-confirmar com o aviso montado na view.

3. Lista de perseverantes: coluna "Responsável" e filtros "sem responsável" e, para o formador, "só os meus". A edição do perseverante mostra o histórico de acompanhamento (historico_do_perseverante: quem e de quando a quando), só leitura.

4. Frequência (presenca/): coluna "Responsável" e o mesmo filtro "só os meus", que no perfil do formador vem marcado por padrão com a opção de ver todos. Não mude a regra de cálculo da frequência.

5. Confira com um teste que excluir_perseverante (NFC002) apaga os acompanhamentos dele e que isso não quebra a tela de exclusão.

6. Telas vazias (core/vazio.html) para o filtro "só os meus" sem resultado ("Você ainda não tem perseverantes · Ver todos").

7. Testes em cadastros/tests e presenca/tests. Rode check, test e makemigrations --check --dry-run. Se tudo passar, escreva a sua parte em TESTAR.md (só na seção do T5, em texto simples e curto: o que foi adicionado, onde ver e com qual login, o que deve acontecer e o que não deve; no máximo 10 linhas), depois faça um commit na sua branch (este texto é o pedido explícito de commit; sem push, sem linha Co-Authored-By nem rodapé do Claude) e me mostre o resumo.
```

### T6: grade (pasta `formatech-t6`, branch `resp-grade`)

```
Leia AGENTS.md, PLANO-RESPONSABILIDADES.md, IDEIAS.md (seção "Visão em grade") e core/README-componentes.md. Você é o T6. Só edite os arquivos que a tabela dá para o T6 e a seção "T6" do formatech.css. Ponha o código novo em cronograma/grade.py e cronograma/templates/cronograma/_grade.html; nos arquivos compartilhados com o T7 (views.py, urls.py, services.py) faça só o mínimo para ligar o seu código. Não crie modelos nem migrações. Rode os testes com $env:DB_TEST_NAME="test_formatech_t6" e veja a tela na porta 8006.

1. Nova visão "Grade" no cronograma (?visao=grade, ao lado de Lista e Calendário): formadores ativos nas linhas e as datas da turma nas colunas. Cada célula mostra o tema que o formador dá naquela data, ou fica vazia. No fim de cada linha: a carga e a data da última formação dele. Colunas de datas sem formador ficam destacadas (buraco). Cada célula que gerou aviso da RN001 ganha um selo (avisos_da_formacao). Tudo calculado de Formacao, sem guardar nada (RN005/RN006).
   - A montagem da matriz {formador: {data: formação}} é uma função pura em cronograma/grade.py, que recebe listas simples e roda sem banco (NFM001).
   - Primeira coluna fixa e rolagem horizontal; em tela estreita, a grade cai para a Lista por formador.

2. Arrastar formador para uma data (o jeito do Planning Center): um painel lateral "Formadores" com a carga de cada um, em cartões arrastáveis (arrastar.js). Soltar o cartão na coluna de uma data chama o serviço que já existe: se a formação não tem formador, escalar_formador; se já tem, trocar_formador (que registra a TrocaFormador, RN007). Os avisos da RN001 aparecem depois de soltar, nunca impedem.
   - Sem arrastar (toque, teclado): cada célula tem o link "Escalar" ou "Trocar", que leva às telas que já existem.
   - Só o coordenador vê o painel e as ações; o formador vê a grade só para consulta.

3. Telas vazias (core/vazio.html): turma sem formações; sem formadores ativos.

4. Testes em cronograma/tests/test_grade.py: a função pura da matriz (cada caso e o caso vazio), a troca de visão preservando ?ciclo=, soltar numa data sem formador e numa com formador, aviso sem bloqueio, permissão do formador. Rode check, test e makemigrations --check --dry-run. Se tudo passar, escreva a sua parte em TESTAR.md (só na seção do T6, em texto simples e curto: o que foi adicionado, onde ver e com qual login, o que deve acontecer e o que não deve; no máximo 10 linhas), depois faça um commit na sua branch (este texto é o pedido explícito de commit; sem push, sem linha Co-Authored-By nem rodapé do Claude) e me mostre o resumo.
```

### T7: selos e desfazer (pasta `formatech-t7`, branch `resp-selos`)

```
Leia AGENTS.md, PLANO-RESPONSABILIDADES.md, IDEIAS.md (tabela "Outras ideias") e core/README-componentes.md. Você é o T7. Só edite os arquivos que a tabela dá para o T7 e a seção "T7" do formatech.css. Ponha o código novo em cronograma/selos.py e cronograma/desfazer.py; nos arquivos compartilhados com o T6 (views.py, urls.py, services.py) faça só o mínimo para ligar o seu código. Não crie modelos nem migrações. Rode os testes com $env:DB_TEST_NAME="test_formatech_t7" e veja a tela na porta 8007.

1. Selos no seletor de formador (escalar_formador.html e trocar_formador.html): ao lado do nome de cada formador, ANTES de escolher, mostre os selos da RN001 que a escolha geraria ("já deu este tema", "duas formações seguidas"), a carga na turma e "última vez que deu este tema: 14/03" (ou "nunca deu"). Reaproveite os avisos que já existem (cronograma/avisos.py) calculando para cada formador; não duplique a regra. É aviso, nunca bloqueio, e o formador continua escolhível. A função que monta os selos fica em cronograma/selos.py e recebe listas simples (NFM001).

2. Desfazer no cronograma (usa core/desfazer.py do T2, leia o README de componentes):
   - Escalar formador: o desfazer volta a formação para "sem formador", só se ninguém mudou isso depois.
   - Trocar formador: o desfazer faz a troca de volta, registrando uma NOVA TrocaFormador (RN007: nunca apague nem edite a anterior), só se o formador atual ainda é o que entrou na troca.
   - "Marcar como realizada/cancelada" em lote: o desfazer restaura a situação anterior de cada formação, só das que continuam na situação que a ação deixou.
   - Se algo mudou no meio do caminho, a view avisa "Não dá mais para desfazer: a formação foi alterada" e não faz nada.
   - Os dados do desfazer (formacao_id, o estado anterior) são JSON simples; a regra de "ainda dá para desfazer" fica no serviço, testável sem banco.
   - As views de desfazer ficam só para o coordenador, gravam em transaction.atomic() (NFR001) e consomem o token uma vez.

3. Testes em cronograma/tests/test_selos.py e test_desfazer.py: cada selo e a data da última vez, desfazer de cada ação, o caso "mudou no meio do caminho", token usado duas vezes e permissão. Rode check, test e makemigrations --check --dry-run. Se tudo passar, escreva a sua parte em TESTAR.md (só na seção do T7, em texto simples e curto: o que foi adicionado, onde ver e com qual login, o que deve acontecer e o que não deve; no máximo 10 linhas), depois faça um commit na sua branch (este texto é o pedido explícito de commit; sem push, sem linha Co-Authored-By nem rodapé do Claude) e me mostre o resumo.
```

### T8: documentação (pasta `formatech-t8`, branch `resp-docs`)

```
Leia AGENTS.md, README.md, PRODUCT.md, IDEIAS.md e PLANO-RESPONSABILIDADES.md. Você é o T8. Só edite os arquivos que a tabela dá para o T8 (os .md da raiz). Não mexa em código nem em core/README-componentes.md. Escreva a partir do plano (o código está sendo feito em paralelo pelos outros terminais); onde precisar de um detalhe que só o código tem, deixe uma linha "<!-- conferir na integração: ... -->" em vez de inventar.

1. AGENTS.md: acrescente o app `responsabilidades` à tabela de arquitetura (entidades Frente, AtribuicaoFrente e Acompanhamento; responsável por frentes por formador e acompanhamento de perseverantes); os códigos RN009 e RN010 à tabela de regras, com o texto do plano; e a regra "cadastros não importa responsabilidades: a dependência vai só de responsabilidades para cadastros".

2. PRODUCT.md: no Operating Context e em Capabilities, as frentes e o acompanhamento (o formador acompanha perseverantes e atua em frentes; o coordenador distribui por turma; o formador só consulta). Acrescente um princípio de produto: "Arrastar é reforço, nunca o único caminho" (a base é o seletor e o lote; vale também para o celular).

3. README.md: a tabela de módulos e as funcionalidades com o app novo, o comando carregar_frentes, e a seção de demonstração mencionando a distribuição de exemplo.

4. IDEIAS.md: tire o que já foi feito (a visão em grade, selos no seletor de formador, "última vez que deu este tema") e deixe o que continua para depois (indisponibilidade, sugestão de formador, copiar turma anterior, vaga aberta, acompanhamento de faltas com tarefa, paleta Ctrl+K, painel lateral). Acrescente duas ideias novas desta rodada: o formador registrar anotações de acompanhamento sobre cada perseverante, e "frente" ganhar tarefas e prazos.

5. Mantenha o estilo atual: português, frases curtas, tabelas onde já há tabela. Escreva a sua parte em TESTAR.md (só na seção do T8, em texto simples e curto: quais arquivos de documentação mudaram e o que conferir em cada um; no máximo 10 linhas). Não faça commit de outros arquivos. Faça um commit na sua branch (este texto é o pedido explícito de commit; sem push, sem linha Co-Authored-By nem rodapé do Claude) e me mostre o resumo.
```

---

## Integração (eu, nesta sessão, quando você disser que a Fase 1 terminou)

Na ordem T3, T5, T4, T6, T7, T8, para cada branch: revisar o diff contra a `resp-base`, conferir que só arquivos do dono foram tocados, fazer o merge, resolver os conflitos (esperados só no `formatech.css`, em `cronograma/views.py` e `cronograma/urls.py`) e rodar `check`, `test` e `makemigrations --check` antes da próxima. No fim, abro o app e confiro no navegador: a distribuição (arrastar, seletor, lote, desfazer), o início dos dois perfis, as listas, a grade (arrastar formador), os selos e a documentação contra o código. Nada de push sem você pedir.
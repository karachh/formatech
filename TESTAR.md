# O que testar

Lista simples do que está sendo feito, para você conferir na tela. Cada terminal (T1 a T8) escreve a sua parte aqui quando termina.

## Como usar este arquivo

- Cada terminal escreve **só na sua seção**, em texto simples, sem termos técnicos.
- Cada seção tem estas quatro partes, no máximo 10 linhas no total:
  1. **O que foi adicionado:** uma ou duas frases.
  2. **Onde ver:** o endereço da tela (por exemplo `/distribuicao/`) e com qual login (coordenador ou formador).
  3. **O que deve acontecer:** os passos e o resultado esperado.
  4. **O que não deve acontecer:** erro, tela em branco, algo que quebra.
- As senhas dos logins de demonstração estão em `demo-acesso.txt` (arquivo local, fora do git).
- Marque com `[x]` o que você já testou e funcionou. Se algo falhou, escreva embaixo o que viu.

## Antes de testar (feito na integração)

- O banco de demonstração com frentes e responsáveis se chama `formatech_resp`. Ele já tem 6 formadores, 12 perseverantes, 5 frentes, 2 perseverantes sem responsável e 1 formador sem frente (de propósito).
- Os logins `coordenador.demo` e `formador.demo` e as senhas estão em `demo-acesso.txt`, na parte "formatech_resp".
- Para subir o app com esse banco (cada terminal usa uma porta; troque 8003 pela sua):

```powershell
$env:DB_NAME="formatech_resp"
..\formatech\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8003
```

- Não rode `migrate` nesse banco nas pastas dos terminais: a migração já foi aplicada.

---

## T1: modelo (frentes e acompanhamento, sem tela)

Esta parte não tem tela. É a base: frentes, quem cuida de quê e quem acompanha cada perseverante.

- [ ] Rodar os testes (`python manage.py test responsabilidades`): todos passam.
- [ ] Rodar `python manage.py carregar_frentes` num banco de demonstração: aparecem as 5 frentes (Perseverança, Formação de servos, Formação integral, Consagração à Nossa Senhora, Ruah). Rodar de novo não duplica.
- [ ] Criar um banco de demonstração novo e rodar `popular_demo`: no fim, existem formadores com frentes e perseverantes com responsável, e alguns perseverantes sem responsável de propósito.
- Não deve acontecer: erro ao rodar o comando de novo, ou frente repetida.



## T2: componentes (arrastar e desfazer, sem tela própria)

Também sem tela própria. São as peças que as outras telas vão usar: arrastar cartões, o botão "Desfazer" depois de uma ação e os ícones novos.

- [ ] Rodar os testes (`python manage.py test core`): todos passam.
- [ ] Ver o app normalmente (início, cronograma, cadastros): nada mudou de lugar nem quebrou, nos temas claro e escuro.
- Só dá para ver o arrastar e o "desfazer" funcionando nas telas dos terminais seguintes.



## T3: tela de distribuição

O que vai ter: uma tela nova "Distribuição" (só coordenador), onde se divide os perseverantes entre os formadores e se escolhe as frentes de cada formador. Dá para cadastrar novas frentes.

- **O que foi adicionado:** a tela "Distribuição" (menu Cadastros, depois de Formadores; atalho `g` e `d`). Só o coordenador vê.
- **Onde ver:** `/distribuicao/`, login `coordenador.demo`. Abas "Perseverantes" e "Frentes", e filtro de turma.
- [ ] Perseverantes: escolha um formador no cartão e clique em Mover. Aparece "1 perseverante agora com ..." e o botão Desfazer, que volta ao que era.
- [ ] Marque vários cartões: a barra de baixo atribui a um formador ou remove o responsável. Com o mouse, arraste um cartão (ou os marcados) para outra coluna.
- [ ] Frentes: marque as caixas de um formador e clique em Salvar. Cadastre uma frente (tecla `N`), edite, inative e reative.
- [ ] Avisos no topo (sem responsável, formador sem frente) têm link "Resolver"; sem aviso aparece "Tudo distribuído".
- [ ] Turma encerrada: só consulta, sem caixas nem botões, com a frase explicando.
- [ ] Celular (360 px): as colunas ficam uma embaixo da outra. **Ainda não conferi na tela.**
- **Não deve acontecer:** o formador abrir a tela (erro de permissão), Desfazer funcionar duas vezes, erro ou tela em branco.



## T4: início, listas e fechamento

O que vai ter: o início do coordenador avisa quantos perseverantes estão sem responsável e quantos formadores estão sem frente. O início do formador mostra "Minhas frentes" e "Meus perseverantes". As listas ganham a coluna "Responsável" e uma lista nova de perseverantes sem responsável. O relatório de fechamento ganha a distribuição da turma.

- **Adicionado:** avisos de distribuição no início do coordenador; blocos "Minhas frentes" e "Meus perseverantes" no início do formador; lista "Perseverantes sem responsável"; coluna "Responsável" nas listas; filtro "só os meus"; seção "Distribuição da turma" no fechamento (tela, Excel e PDF).
- **Onde ver:** `/` (coordenador e formador), `/relatorios/listas/` (os dois) e `/relatorios/fechamento/` (coordenador, turma encerrada).
- [ ] Coordenador, início: em "Pendências" aparecem "perseverantes sem responsável" e "formadores sem frente" com a contagem; o item zerado some; tudo zerado mostra "Nada pendente". O link para a Distribuição só aparece depois que a tela do T3 estiver integrada.
- [ ] Formador, início: vê as frentes dele e os perseverantes dele com frequência e faltas seguidas (aparecem a partir de 2; abaixo disso, "—"). Sem atribuição, uma mensagem curta.
- [ ] Formador, `/relatorios/listas/`: só 3 listas, já filtradas por "só os meus"; "Ver todos" mostra a turma toda. Coordenador vê 5 listas e a coluna "Responsável".
- [ ] Fechamento de turma encerrada: seção "Distribuição da turma" na tela, no Excel e no PDF.
- Não deve: o formador ver "Formações sem presença" ou "Formadores sem formação"; erro ou tela em branco em turma sem frentes ou sem perseverantes.



## T5: cadastros e presença

O que vai ter: a lista de formadores mostra as frentes e quantos perseverantes cada um acompanha. A lista de perseverantes e a frequência mostram o responsável e têm o filtro "só os meus". Ao inativar um formador que tem perseverantes, a tela avisa. A edição do perseverante mostra quem o acompanhou e quando.

- **Adicionado:** em Formadores, as colunas "Frentes" (até 3, depois "+N") e "Perseverantes" (quantos acompanha). Em Perseverantes e Frequência, a coluna "Responsável" e o filtro "Responsável" (Todos, Sem responsável, Só os meus). Na edição do formador, as frentes (só leitura); na do perseverante, quem o acompanhou e de quando a quando.
- **Onde ver:** `/formadores/` e `/perseverantes/` (coordenador); `/frequencia/` e `/perseverantes/` (formador, com o login de um formador que tenha perseverantes).
- **Deve acontecer:** clicar em "Inativar" num formador que tem perseverantes abre a confirmação com "Marina acompanha 3 perseverantes; eles ficam sem responsável até você redistribuir" (no lote, a lista de quem acompanha alguém), e inativar funciona. Na Frequência, o formador abre com "Só os meus" marcado; escolher "Todos" mostra a turma toda. Sem perseverantes, aparece "Você ainda não tem perseverantes · Ver todos". Excluir a pedido um perseverante apaga também o histórico dele.
- **Não deve acontecer:** o aviso bloquear a inativação, erro ou tela em branco sem turma em andamento, mudança nos números de presença ao filtrar.



## T6: grade do cronograma

O que vai ter: uma terceira visão no cronograma, "Grade", com os formadores nas linhas e as datas nas colunas. Dá para arrastar um formador da lateral e soltar numa data para escalar ou trocar.

- Adicionado: visão "Grade" no cronograma (formadores nas linhas, datas nas colunas, carga e última data no fim) e painel para arrastar formador até uma data.
- Onde ver: `/cronograma/?visao=grade` com `coordenador.demo`; com `formador.demo`, `/meu-cronograma/?visao=grade` (só consulta).
- [ ] Datas sem formador aparecem destacadas; células com aviso de "já ministrou o tema" mostram o selo "Aviso".
- [ ] Arrastar um formador da lateral para uma data sem formador escala; para uma data com formador, troca. O aviso, se houver, aparece depois de gravar. A mensagem traz o botão Desfazer.
- [ ] Sem arrastar, cada célula tem o link "Escalar" ou "Trocar". Tela estreita (celular): a grade vira uma lista por formador.
- [ ] Turma sem formações e sem formadores ativos mostram a tela vazia certa.
- Não deve acontecer: aviso impedindo a gravação; painel, arrastar ou links aparecendo para o formador; perder a turma escolhida ao trocar Lista, Calendário e Grade.



## T7: selos e desfazer no cronograma

O que vai ter: ao escolher o formador de uma formação, cada nome mostra avisos antes de você escolher (já deu este tema, duas formações seguidas), a carga e a última vez que deu o tema. Depois de escalar, trocar ou marcar como realizada em lote, aparece o botão "Desfazer".

- **Onde ver:** `/cronograma/`, com o login do coordenador. Escalar (botão na linha da formação sem formador) e Trocar (formação com formador).
- [ ] Cada formador aparece numa lista com os avisos ao lado do nome ("já deu este tema", "duas formações seguidas"), quantas formações tem na turma e "deu este tema em 14/03" ou "nunca deu este tema". Todos continuam escolhíveis.
- [ ] Escalar, trocar e "marcar como realizada/cancelada" em lote mostram o botão "Desfazer" na mensagem. Escalar volta para "sem formador"; trocar faz a troca de volta (aparece mais uma linha no histórico de trocas, a antiga continua); o lote devolve a situação anterior.
- [ ] Se outra pessoa mexer na formação depois, "Desfazer" avisa "Não dá mais para desfazer: a formação foi alterada" e não muda nada. Clicar duas vezes no mesmo "Desfazer" também não faz nada.
- Não deve acontecer: aviso impedindo escolher um formador, tela em branco, histórico de trocas apagado, formador logado conseguir desfazer.



## T8: documentação

O que vai ter: README, AGENTS, PRODUCT e IDEIAS atualizados com as frentes e o acompanhamento. Sem tela: é só ler.

- [ ] AGENTS.md: app `responsabilidades` na tabela, RN009 e RN010, e a regra de que `cadastros` não importa `responsabilidades`.
- [ ] PRODUCT.md: frentes e acompanhamento no contexto e nas capacidades, e o princípio "Arrastar é reforço".
- [ ] README.md: tabela de módulos, `carregar_frentes` e a distribuição de exemplo na demonstração (9 com responsável, 2 sem, 1 formador sem frente); linha nova de grade, avisos e Desfazer.
- [ ] IDEIAS.md: grade, selos e "última vez" saíram; entraram anotações de acompanhamento e tarefas nas frentes.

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

_(O T3 preenche aqui quando terminar.)_



## T4: início, listas e fechamento

O que vai ter: o início do coordenador avisa quantos perseverantes estão sem responsável e quantos formadores estão sem frente. O início do formador mostra "Minhas frentes" e "Meus perseverantes". As listas ganham a coluna "Responsável" e uma lista nova de perseverantes sem responsável. O relatório de fechamento ganha a distribuição da turma.

_(O T4 preenche aqui quando terminar.)_



## T5: cadastros e presença

O que vai ter: a lista de formadores mostra as frentes e quantos perseverantes cada um acompanha. A lista de perseverantes e a frequência mostram o responsável e têm o filtro "só os meus". Ao inativar um formador que tem perseverantes, a tela avisa. A edição do perseverante mostra quem o acompanhou e quando.

_(O T5 preenche aqui quando terminar.)_



## T6: grade do cronograma

O que vai ter: uma terceira visão no cronograma, "Grade", com os formadores nas linhas e as datas nas colunas. Dá para arrastar um formador da lateral e soltar numa data para escalar ou trocar.

_(O T6 preenche aqui quando terminar.)_



## T7: selos e desfazer no cronograma

O que vai ter: ao escolher o formador de uma formação, cada nome mostra avisos antes de você escolher (já deu este tema, duas formações seguidas), a carga e a última vez que deu o tema. Depois de escalar, trocar ou marcar como realizada em lote, aparece o botão "Desfazer".

_(O T7 preenche aqui quando terminar.)_



## T8: documentação

O que vai ter: README, AGENTS, PRODUCT e IDEIAS atualizados com as frentes e o acompanhamento.

_(O T8 preenche aqui quando terminar.)_

# Ideias para depois

Ideias que saíram da pesquisa de sistemas parecidos (Planning Center, Breeze, Homebase, Canvas, Notion, Linear) e que **não entram agora**. Cada uma diz de onde veio, o que muda no FORMATECH e o que ela exige.

---

## Visão em grade (formadores × datas)

**De onde veio:** a "matrix view" do Planning Center Services.

**Como seria:** uma tabela com os formadores nas linhas e as datas da turma nas colunas. Cada célula mostra o tema que o formador dá naquela data, ou fica vazia. Na mesma tela aparecem:

- a **carga** de cada formador numa coluna no fim da linha, junto com a data da última formação dele;
- as **colunas sem ninguém** (formação sem formador) destacadas, como um buraco na escala;
- um **selo** quando a escalação gera aviso da RN001 ("já deu este tema", "duas formações seguidas");
- (depois) um **riscado** nas datas em que o formador está indisponível, se a ideia de indisponibilidade entrar.

**Por que vale a pena:** junta numa tela só o que hoje está em três ("Cronograma", "Carga por formador" e "Histórico de temas"). É a tela em que o coordenador enxerga a escala inteira de uma vez.

**O que exige:**
- nada novo no banco (RN005/RN006), porque é tudo calculado a partir de `Formacao`;
- uma função em `cronograma/services.py` que monte a matriz `{formador: {data: formacao}}`;
- uma tabela larga, com a primeira coluna fixa e rolagem horizontal; no celular, cair para a lista por formador;
- encaixe natural como mais uma opção em "Lista | Calendário | **Grade**" no cronograma, já que a troca de visões vai ser implementada agora.

---

## Outras ideias da pesquisa que ficaram de fora

| Ideia | De onde veio | O que muda | Exige |
|---|---|---|---|
| **Indisponibilidade do formador** | Planning Center (blockout dates) | O formador marca "não posso em 14/03" no "Meu cronograma", e o coordenador vê isso na hora de escalar. | Modelo novo `Indisponibilidade` (herda `RegistroBase`) e uma migração. |
| **Sugestão de formador** | Auto-schedule do Planning Center | Ao escalar, mostra os 3 mais indicados: quem nunca deu o tema e quem está com menos carga. Só sugere, nunca escala sozinho (RN001). | Só cálculo em `cronograma/services.py`. |
| **Selos de aviso no seletor de formador** | Planning Center (conflict badge) | O aviso aparece ao lado do nome **antes** de escolher, e não depois de salvar. | Só cálculo e template. |
| **"Última vez que deu este tema"** | Planning Center (last scheduled) | Texto pequeno ao lado de cada formador no seletor. | Só cálculo. |
| **Copiar a turma anterior** | Homebase, Shiftrio ("copy last week") | Ao abrir uma turma vazia, cria as formações como rascunho a partir da turma anterior, com datas deslocadas e sem formador. | Serviço de cópia e confirmação na tela. |
| **Vaga aberta** | Shiftrio (open shifts) | A formação sem formador aparece para todos os formadores, e quem se oferece entra. Fica registrado como fato (RN007). | Um modelo para a candidatura ou reaproveitamento de `TrocaFormador`. |
| **Acompanhamento de faltas** | Breeze (Follow Ups) | Abaixo da lista "faltou 3 seguidas", um "falar com fulano" com responsável e prazo. | Modelo novo de tarefa. |
| **Paleta Ctrl+K** | Linear | Busca única para pular para uma tela, uma pessoa ou uma formação. | JS maior e um endpoint de busca. Vem depois dos atalhos simples. |
| **Painel lateral para edição longa** | Carbon (side panel) | A edição de perseverante abre ao lado da lista, em vez de numa página própria. | CSS e template. Só vale se o formulário crescer. |

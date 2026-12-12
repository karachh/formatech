# Ideias para depois

Ideias que saíram da pesquisa de sistemas parecidos (Planning Center, Breeze, Homebase, Canvas, Notion, Linear) e que **não entram agora**. Cada uma diz de onde veio, o que muda no FORMATECH e o que ela exige.

Já feitas e fora desta lista: os selos de aviso no seletor de formador e a "última vez que deu este tema".

---

| Ideia | De onde veio | O que muda | Exige |
|---|---|---|---|
| **Visão em grade** | Planning Center (matrix view) | Formadores nas linhas e datas nas colunas, com a carga no fim e as datas sem formador destacadas. Chegou a ser feita e saiu em 12/12/2026: a Lista e o Calendário bastaram. | Só cálculo e template; nada novo no banco. |
| **Indisponibilidade do formador** | Planning Center (blockout dates) | O formador marca "não posso em 14/03" no "Meu cronograma", e o coordenador vê isso na hora de escalar. | Modelo novo `Indisponibilidade` (herda `RegistroBase`) e uma migração. |
| **Sugestão de formador** | Auto-schedule do Planning Center | Ao escalar, mostra os 3 mais indicados: quem nunca deu o tema e quem está com menos carga. Só sugere, nunca escala sozinho (RN001). | Só cálculo em `cronograma/services.py`. |
| **Copiar a turma anterior** | Homebase, Shiftrio ("copy last week") | Ao abrir uma turma vazia, cria as formações como rascunho a partir da turma anterior, com datas deslocadas e sem formador. | Serviço de cópia e confirmação na tela. |
| **Vaga aberta** | Shiftrio (open shifts) | A formação sem formador aparece para todos os formadores, e quem se oferece entra. Fica registrado como fato (RN007). | Um modelo para a candidatura ou reaproveitamento de `TrocaFormador`. |
| **Acompanhamento de faltas com tarefa** | Breeze (Follow Ups) | Abaixo da lista "faltou 3 seguidas", um "falar com fulano" com responsável (o do acompanhamento) e prazo. | Modelo novo de tarefa. |
| **Paleta Ctrl+K** | Linear | Busca única para pular para uma tela, uma pessoa ou uma formação. | JS maior e um endpoint de busca. Vem depois dos atalhos simples. |
| **Painel lateral para edição longa** | Carbon (side panel) | A edição de perseverante abre ao lado da lista, em vez de numa página própria. | CSS e template. Só vale se o formulário crescer. |
| **Anotações de acompanhamento** | Breeze (notes) | O formador registra anotações sobre cada perseverante que acompanha ("conversamos sobre a falta de março"), com data. Cada anotação é um fato, não se sobrescreve (RN007). | Modelo novo `Anotacao` ligado ao `Acompanhamento` (herda `RegistroBase`), migração e tela só para o responsável e o coordenador. |
| **Tarefas e prazos nas frentes** | Planning Center, Breeze | Cada frente ganha tarefas ("organizar o retiro da turma") com responsável entre os formadores da frente e prazo. | Modelo novo `Tarefa` ligado a `Frente`, migração e uma lista de pendências no início do formador. |

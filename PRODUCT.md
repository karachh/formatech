# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Coordenador** do Ministério de Formação de um grupo de oração jovem da Renovação Carismática Católica (RCC). Monta o cronograma anual, escala formadores, lança presença em lote, consulta cobertura da apostila, carga e frequência. Usa o sistema no computador e no celular.
- **Formador**: servo que ministra as formações. Consulta a própria escala e os temas que já ministrou. Também acompanha perseverantes e atua em frentes: vê os dele e as frentes dele, sem editar (e pode filtrar "só os meus" nas listas e na frequência). Usa no computador e no celular.

## Product Purpose

Substituir planilha, papel e mensagens de grupo na organização anual da "Perseverança", a turma que segue uma trilha de formações para se tornar servo do ministério. O núcleo é a alocação de formadores: quem já ministrou quais temas, quantas formações cada um deu, quem está escalado em cada data e qual parte da apostila ainda não foi coberta no ciclo.

## Positioning

Regras de qualidade da escala são conselho, nunca lei: o sistema avisa (ex.: "formador já deu este tema") mas nunca bloqueia. A decisão final é sempre humana.

## Operating Context

- Ciclo anual (aberto/encerrado), com perseverantes, formadores, temas da apostila (e opcionais).
- Formação: data, tema, formador, situação (prevista, realizada, cancelada), troca de formador com histórico.
- Frentes (ex.: Perseverança, Ruah) e acompanhamento: a cada turma, o coordenador distribui os formadores por frente e o perseverante a um responsável. Trocar o responsável fecha o acompanhamento anterior e abre outro, com histórico.
- Presença por encontro: presente, ausente, justificado; marca-se só as exceções.
- Exportação do cronograma do mês em texto para colar no grupo de mensagens do ministério; relatório de fechamento do ciclo em Excel e PDF.
- Páginas renderizadas no servidor (Django templates), sem frontend em JavaScript nem API separada.

## Capabilities and Constraints

- Dois perfis: coordenador (acesso completo) e formador (consulta).
- Responsabilidades: o coordenador define por turma as frentes e os ministérios (0 ou mais) de cada formador e o responsável de cada perseverante; o formador só consulta. Turma encerrada é só consulta. Responsabilidades incompletas são aviso, nunca bloqueio.
- Termos do domínio em português: ciclo, perseverante, formador, tema, apostila, formação, escala, presença, cobertura, carga, frequência, frente, acompanhamento, responsável.
- Nada calculável é armazenado (contagens são derivadas).

## Brand Commitments

Nome: FORMATECH, sem logo. Identidade visual: tema "Couro e ouro" (mundo sacro: couro, ouro de folha e vinho, com a pintura de um santo no cabeçalho de cada área), escuro por padrão e claro no botão, fontes Young Serif, Source Sans 3 e Cinzel Decorative (só na marca); paleta e papel de cada cor em `core/static/core/formatech.css`, regras em `DESIGN.md`.

## Evidence on Hand

Não há dados reais de clientes nem fotos. Protótipos usam dados ilustrativos marcados como fictícios.

## Product Principles

1. Avisar, nunca bloquear: a decisão é do coordenador.
2. A próxima formação e quem está escalado vêm primeiro.
3. Lançar presença tem que ser rápido, inclusive no celular, durante o encontro.
4. Linguagem do ministério, não de sistema corporativo.
5. Arrastar é reforço, nunca o único caminho: a base é o seletor e o lote, que funcionam sem JavaScript e no celular. Arrastar só liga onde há mouse.

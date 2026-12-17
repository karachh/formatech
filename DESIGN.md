---
name: FORMATECH
description: Sistema do Ministério de Formação no tema "Couro e ouro": o mundo sacro (couro, ouro de folha e vinho) com a pintura de um santo no cabeçalho de cada área.
colors:
  couro: "#17110C"
  couro-superficie: "#1E1610"
  couro-linha: "#3D2E20"
  moldura: "#8A6D47"
  ouro: "#DCAA3C"
  ouro-escuro: "#8C600A"
  vinho: "#7D2630"
  vinho-claro: "#E07A84"
  pergaminho-tinta: "#EFE3C8"
  pedra: "#ECE6DC"
  pedra-superficie: "#F8F4EC"
  tinta-clara: "#1F1710"
  verde-ativo: "#2E6B45"
  verde-ativo-escuro: "#7FC497"
typography:
  marca:
    fontFamily: "'Cinzel Decorative', 'Young Serif', serif"
    fontWeight: 700
  titulo:
    fontFamily: "'Young Serif', Georgia, serif"
    fontWeight: 400
  texto:
    fontFamily: "'Source Sans 3', system-ui, sans-serif"
    fontSize: "16.5px"
    lineHeight: 1.5
    fontFeature: "tnum"
rounded:
  raio: "8px"
  raio-p: "5px"
---

# FORMATECH · tema "Couro e ouro"

Escolhido em 12/12/2026 entre cinco direções católicas (vitral, gradual, missal, couro e ouro, ordo). Vem do mundo "sacro" do app de estudos do dono. É uma tela de trabalho: o mundo entra pela cor, pela tipografia, pela pintura do cabeçalho e por um gesto próprio (o arco), nunca pela organização da tela, que segue o padrão de sistema (menu lateral, cabeçalho, blocos, tabelas, botões comuns).

## Temas

- **Escuro (padrão):** chão e blocos em couro, texto em pergaminho, ouro para ação e foco. Só quem escolheu "claro" no botão fica no claro (`localStorage` `formatech-tema`).
- **Claro:** pedra clara com o menu ainda em couro; o ouro escurece para manter contraste.
- Os tokens ficam em `core/static/core/formatech.css`, em `:root` e `:root[data-tema="escuro"]`. As telas usam só os tokens, nunca a cor crua.

## Papéis das cores

Os nomes vêm do tema anterior e continuam nos templates:

| Token | Papel | Cor |
|---|---|---|
| `--tenda` / `--tenda-forte` | formação em foco, ação principal | ouro |
| `--placa` | pendências | vinho claro |
| `--lago` / `--lago-forte` | listas e cronograma; o forte é o vinho (ausente, "a escalar") | superfície / vinho |
| `--campo` / `--campo-forte` | cadastro; o forte é o verde de "ativo", "realizada" e "presente" | verde |
| `--lilas` / `--lilas-forte` | pessoas e carga | bronze |
| `--madeira` | observação (RN001/RN010): placa de couro com letra dourada, aviso que nunca bloqueia | couro + ouro |
| `--moldura` / `--filete` | contornos de botão, campo e bloco | bronze |
| `--etq-rcc` / `--etq-fogo` / `--etq-paroquia` / `--etq-civil` / `--etq-ministerio` (texto: `--etq-texto`) | etiqueta dos outros compromissos do calendário (RCC, Fogo, Paróquia, Civil, Ministério) | azul / roxo / marrom / verde / verde-azulado |

## Regras

- **Pinturas:** o topo é sempre o *São Jerônimo escrevendo* (Caravaggio), numa faixa 2:1 inteira à direita, fundida no couro por máscara, com filete dourado embaixo; ali o texto é sempre claro. Cada área do menu tem outra pintura ao fundo do conteúdo (`SANTOS` em `core/menu.py`), sem repetir: fixa à direita, já apagada no arquivo (menos cor, luz e contraste), sumindo para a esquerda; no claro ela multiplica sobre a pedra. O login usa o Consolador de Bloch em tela cheia.
- **Bloco (`.lobo`):** moldura reta, raio de 8px, borda de 1px, um filete dourado de 1px 4px para dentro (`outline-offset`) e fundo 90% opaco, para a pintura da área aparecer de leve. Nada de contorno ondulado.
- **Arco pleno:** é o gesto do tema. Aparece na trilha da apostila, nos números dos temas e no bloco de data. Sem auréola nem disco atrás.
- **Botões:** retos (raio de 5px), texto sem serifa, a seta na ponta sem disco. O principal é ouro; o secundário é só contorno.
- **Títulos** em Young Serif, que tem um peso só: `font-synthesis-weight: none` evita o negrito falso. Texto, botão e número em Source Sans 3, com números tabulares. Cinzel Decorative só na marca.
- **Cabeçalho de tabela** em versalete pequeno com espaçamento (`letter-spacing: .08em`).

## Não fazer

- Não usar cor crua nas telas: sempre o token do papel.
- Não usar vermelho de alerta para aviso de escala: aviso é a placa de couro (RN001).
- Não pôr ornamento além da pintura do cabeçalho e do arco.

# FORMATECH

Sistema web para organizar as formações do Ministério de Formação de um grupo de oração jovem da Renovação Carismática Católica (RCC).

Substitui a planilha, o papel e as mensagens de grupo na organização anual da "Perseverança", a turma que segue uma trilha de formações para se tornar servo do ministério. O núcleo é a **alocação de formadores**: quem já ministrou quais temas, quantas formações cada um deu, quem está escalado em cada data e qual parte da apostila ainda não foi coberta na turma.

## Funcionalidades

- Cadastro de turmas, perseverantes, formadores e temas da apostila.
- **Responsabilidades:** o coordenador define as frentes e os ministérios de cada formador e o responsável de cada perseverante, por turma, com histórico. Arrastar cartões é opcional; o seletor e o lote bastam. O formador consulta os dele. Responsabilidades incompletas geram aviso, não bloqueio.
- Cronograma da turma, com escala de formadores e **avisos que não bloqueiam** (ex.: formador que já ministrou aquele tema).
- **Agendar** no Cronograma abre duas opções: formação ou outro compromisso (frentes da igreja, feriados), com descrição, data inicial e final (vários dias viram uma faixa no calendário), horário, local e etiqueta de cor (RCC, Fogo, Paróquia, Civil). Formação e compromisso podem ficar sem data e esperam no quadro "Sem data", no fim da tela, onde "Agendar data" abre o cadastro num pop-up.
- Troca de formador com histórico.
- Avisos ao lado de cada nome antes de escalar e **Desfazer** depois de escalar, trocar, mudar situação ou distribuir.
- Presença em lote, uma tela por encontro, marcando só as exceções.
- Consultas: cobertura da apostila (visão do Cronograma), carga e histórico de temas (abas de Formadores) e frequência (aba de Perseverantes).
- Exportação do cronograma do mês em texto, para colar no grupo de mensagens (botão no Cronograma).
- Relatório de fechamento em Excel e PDF, aberto pela turma encerrada em Turmas.
- Dois perfis: coordenador (acesso completo, inclusive criar e desativar usuários) e formador (consulta a própria escala, as frentes e os perseverantes dele).

Uma decisão orienta o sistema: **regras de qualidade da escala são conselho, nunca lei**. O sistema avisa, mas a decisão final é sempre humana.

### Telas

| Coordenador | O que mora nela |
|---|---|
| Início | próxima formação, pendências, frequência, carga e calendário |
| Cronograma | visões Lista, Calendário e Cobertura; agendar formação ou outro compromisso, quadro "Sem data", escalar, trocar, presença e exportar o mês |
| Turmas | cadastro e, na turma encerrada, o relatório de fechamento |
| Perseverantes | abas Lista e Frequência, com uma turma escolhida para as duas |
| Formadores | abas Cadastro, Carga e Histórico de temas |
| Responsabilidades | abas Perseverantes, Frentes e Ministérios: responsável de cada perseverante e frentes e ministérios de cada formador |
| Temas, Nomes para GP, Usuários | cadastros simples |

O formador vê quatro: Início, Cronograma (com os temas que já ministrou), Perseverantes e Nomes para GP (consulta e adiciona; editar e excluir são do coordenador).

## Arquitetura

Monolito modular em camadas (view → serviço → repositório → modelo), com páginas renderizadas no servidor. As restrições estruturais ficam no PostgreSQL (`CHECK`, `UNIQUE`, `EXCLUDE`). Padrões usados: Repository, Strategy (avisos de escala) e Template Method (exportações). Detalhes e regras de código em [AGENTS.md](AGENTS.md).

| Módulo | Faz |
|---|---|
| `core` | base compartilhada: layout, menu, tema, componentes (arrastar, desfazer) |
| `acesso` | login, perfis e usuários |
| `cadastros` | ciclos, perseverantes, formadores e temas |
| `cronograma` | formações, outros compromissos, escala, avisos, cobertura e carga |
| `presenca` | presença em lote e frequência |
| `responsabilidades` | frentes e ministérios dos formadores e responsável de cada perseverante |
| `relatorios` | painel inicial e relatório de fechamento |

**Stack:** Python 3.10+, Django 5.2, PostgreSQL 18 (Docker), openpyxl e ReportLab.

## Como rodar

Pré-requisitos: Python 3.10+, Docker com Compose.

```bash
git clone https://github.com/karachh/formatech.git && cd formatech
python3 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # preencha DB_PASSWORD
docker compose up -d              # sobe o PostgreSQL
python manage.py migrate
python manage.py carregar_temas   # opcional: temas da apostila
python manage.py carregar_frentes # opcional: as 5 frentes iniciais
python manage.py carregar_ministerios # opcional: os 7 ministérios iniciais
python manage.py createsuperuser # no perfil, responda "coordenador"
python manage.py runserver        # http://127.0.0.1:8000/
```

Só o primeiro usuário sai do `createsuperuser`. Os outros são criados pelo coordenador em **Cadastros → Usuários**, e o login de cada formador é ligado ao cadastro dele em **Formadores**.

### Dados de demonstração

Para explorar o sistema sem dados reais, o comando `popular_demo` preenche um banco **vazio** com uma turma fictícia: formadores, perseverantes, formações aos sábados (passadas e futuras), presenças lançadas e nomes para GP. Também carrega as frentes (`carregar_frentes`) e distribui frentes e perseverantes entre os formadores, para a tela de Responsabilidades ter o que mostrar. Ficam 9 perseverantes com responsável e 2 sem, 5 formadores com frentes e 1 sem, e uma troca de responsável para aparecer no histórico. As datas são relativas ao dia em que ele roda.

```bash
# Um banco separado, só para a demonstração:
docker compose exec db createdb -U formatech formatech_demo
# Windows (PowerShell): $env:DB_NAME="formatech_demo"
export DB_NAME=formatech_demo
python manage.py migrate
python manage.py popular_demo          # mostra no fim a senha do login formador.demo
python manage.py createsuperuser       # seu coordenador nesse banco
python manage.py runserver
```

Para voltar ao banco normal, abra um terminal novo (ou apague a variável `DB_NAME`). O comando recusa banco que já tenha turmas, formadores ou nomes para GP, e recusa rodar com `DEBUG=False` sem `--permitir-producao`.

Testes: `python manage.py test`. Para desligar o banco: `docker compose down` (os dados ficam no volume).

### Sem Docker

Dá para usar um PostgreSQL instalado direto no computador (versão 14 ou mais nova). Entre como administrador (`psql -U postgres`; no Windows o `psql` fica em `C:\Program Files\PostgreSQL\<versão>\bin`) e crie o usuário e o banco:

```sql
CREATE ROLE formatech LOGIN CREATEDB PASSWORD 'a-mesma-do-DB_PASSWORD';
CREATE DATABASE formatech OWNER formatech;
```

O `CREATEDB` é necessário para os testes, que criam um banco próprio. Se o usuário já existe e o PostgreSQL recusa a senha do `.env`, troque o primeiro comando por `ALTER ROLE formatech CREATEDB PASSWORD '...';`. No `.env`, ajuste `DB_PORT` para a porta do servidor (o padrão é 5432), pule o `docker compose up` e siga do `migrate` em diante. Nos dados de demonstração, crie o banco com `createdb -U postgres -O formatech formatech_demo`.

### Testes automáticos

A cada pull request, e a cada envio para a `main`, o GitHub roda `check`, a conferência de migrações e os testes ([.github/workflows/testes.yml](.github/workflows/testes.yml)).

## Publicar na internet (Vercel + Neon, plano gratuito)

O site roda na **Vercel** e os dados ficam num PostgreSQL do **Neon**. A Vercel não guarda dados: tudo o que for cadastrado vai para o Neon, e quem abrir o endereço (no computador ou no celular) vê a mesma base.

1. **Projeto:** com o código no GitHub, em vercel.com faça **Add New → Project** e importe o repositório. A Vercel reconhece o Django pelo `manage.py`, usa o Python do `.python-version` e roda o `collectstatic` sozinha.
2. **Banco:** no projeto, **Storage → Create Database → Neon** (região perto do projeto, ex.: Washington, D.C.). A integração cria a variável `DATABASE_URL` (conexão *pooled*, com `-pooler` no endereço) e também a `DATABASE_URL_UNPOOLED`.
3. **Variáveis:** em **Settings → Environment Variables**, adicione `SECRET_KEY` (um texto longo e aleatório, ex.: `python -c "import secrets; print(secrets.token_urlsafe(50))"`). Não defina `DEBUG`: sem ela o site roda em modo produção. Depois faça **Redeploy**.
4. **Migrações (automáticas):** a cada deploy de **produção**, o `build.py` (chamado pelo `[tool.vercel.scripts]` do `pyproject.toml`) roda o `migrate` pela conexão direta (`DATABASE_URL_UNPOOLED` ou `FORMATECH_DATABASE_URL_UNPOOLED`) e cria as frentes e os ministérios iniciais se ainda não houver nenhum. Se der erro, o build falha e o site fica na versão anterior. Deploy de preview não mexe no banco. Como a migração roda antes de o código novo entrar no ar, a versão antiga convive por alguns instantes com o banco novo: prefira migrações que só acrescentam (coluna nova, tabela nova).
5. **Só na primeira vez,** do seu computador, com a conexão direta copiada do painel:

   ```bash
   # Windows (PowerShell): $env:DATABASE_URL="postgresql://..."
   export DATABASE_URL="postgresql://..."
   python manage.py carregar_temas
   python manage.py createsuperuser   # perfil: coordenador
   unset DATABASE_URL
   ```
6. Os formadores são criados pelo coordenador em **Cadastros → Usuários**. Mande para eles o endereço `https://<projeto>.vercel.app`.

Domínio próprio: adicione-o na Vercel e inclua nas variáveis `ALLOWED_HOSTS` (ex.: `formatech.com.br`) e `CSRF_TRUSTED_ORIGINS` (ex.: `https://formatech.com.br`).

## Backup e restauração

O banco tem dados pessoais (nomes, WhatsApp, observações, presença). Faça um backup antes de publicar uma mudança com migração e de tempos em tempos. É preciso ter o `pg_dump` e o `pg_restore` numa versão igual ou mais nova que a do servidor (a versão do Neon aparece no painel). Use a conexão direta (`DATABASE_URL_UNPOOLED`), não a com `-pooler`.

```bash
mkdir -p backups
# Windows (PowerShell): $env:URL="postgresql://..." e use $env:URL nos comandos
export URL="postgresql://..."
pg_dump --format=custom --no-owner --no-privileges --file=backups/formatech-AAAA-MM-DD.dump "$URL"
```

Para restaurar, teste antes num banco vazio (no Neon, um *branch* ou um banco novo) e confira os dados:

```bash
pg_restore --no-owner --no-privileges --exit-on-error --dbname="$URL_DO_BANCO_VAZIO" backups/formatech-AAAA-MM-DD.dump
```

Para escrever por cima de um banco que já tem dados, acrescente `--clean --if-exists --single-transaction`: **isso apaga o que está nas tabelas** e, se algo falhar, nada muda. Faça um backup do estado atual antes. O painel do Neon também oferece restauração a um ponto no tempo, com prazo que depende do plano.

A pasta `backups/` e os arquivos `.dump` ficam fora do Git. Guarde-os num lugar protegido e apague os antigos: quem pediu a exclusão dos próprios dados continua dentro dos backups feitos antes. Depois de restaurar um backup antigo, exclua de novo quem tinha pedido.

## Segurança

- **Login:** 5 erros do mesmo login a partir do mesmo IP, 20 erros do mesmo IP ou 50 erros do mesmo login somando todos os IPs, em 15 minutos, bloqueiam as tentativas.
- **HTTPS:** em produção o site redireciona para HTTPS e envia HSTS por 30 dias (variável `SECURE_HSTS_SECONDS` para mudar). O `check --deploy` ainda avisa sobre `includeSubDomains` e `preload`, deixados de fora de propósito.
- **`/admin/` do Django:** só entra quem veio do `createsuperuser`. Ele grava direto no banco, **sem as regras do app**: trocar o formador ali não registra a troca (RN007), e situação, datas e presença não passam pelas conferências das telas. Use só para correção que as telas não fazem.

---

Nasceu como projeto da disciplina de Construção de Software (Engenharia de Software, UEM), desenvolvido com Bruno Viana Felix da Silva e Murilo de Bortoli Agudo.

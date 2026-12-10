# FORMATECH

Sistema web para organizar as formações do Ministério de Formação de um grupo de oração jovem da Renovação Carismática Católica (RCC).

Substitui a planilha, o papel e as mensagens de grupo na organização anual da "Perseverança", a turma que segue uma trilha de formações para se tornar servo do ministério. O núcleo é a **alocação de formadores**: quem já ministrou quais temas, quantas formações cada um deu, quem está escalado em cada data e qual parte da apostila ainda não foi coberta no ciclo.

## Funcionalidades

- Cadastro de ciclos, perseverantes, formadores e temas da apostila.
- Cronograma do ciclo, com escala de formadores e **avisos que não bloqueiam** (ex.: formador que já ministrou aquele tema).
- Troca de formador com histórico.
- Presença em lote, uma tela por encontro, marcando só as exceções.
- Consultas: cobertura da apostila, histórico de temas por formador, carga por formador e frequência da turma.
- Exportação do cronograma do mês em texto, para colar no grupo de mensagens.
- Relatório de fechamento do ciclo em Excel e PDF.
- Dois perfis: coordenador (acesso completo, inclusive criar e desativar usuários) e formador (consulta a própria escala).

Uma decisão orienta o sistema: **regras de qualidade da escala são conselho, nunca lei**. O sistema avisa, mas a decisão final é sempre humana.

## Arquitetura

Monolito modular em camadas (view → serviço → repositório → modelo), com páginas renderizadas no servidor. As restrições estruturais ficam no PostgreSQL (`CHECK`, `UNIQUE`, `EXCLUDE`). Padrões usados: Repository, Strategy (avisos de escala) e Template Method (exportações). Detalhes e regras de código em [AGENTS.md](AGENTS.md).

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
python manage.py createsuperuser # no perfil, responda "coordenador"
python manage.py runserver        # http://127.0.0.1:8000/
```

Só o primeiro usuário sai do `createsuperuser`. Os outros são criados pelo coordenador em **Cadastros → Usuários**, e o login de cada formador é ligado ao cadastro dele em **Formadores**.

Testes: `python manage.py test`. Para desligar o banco: `docker compose down` (os dados ficam no volume).

---

Nasceu como projeto da disciplina de Construção de Software (Engenharia de Software, UEM), desenvolvido com Bruno Viana Felix da Silva e Murilo de Bortoli Agudo.

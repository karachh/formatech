# AGENTS.md — FORMATECH

Como trabalhar neste repositório, para pessoas e agentes de IA.

## Stack

Python 3.10+, Django 5.2, PostgreSQL em Docker (`docker compose`) e `django-environ` lendo o `.env`. As páginas são renderizadas no servidor com templates do Django: **não há API separada nem frontend em JavaScript**.

## Arquitetura

Monolito modular em camadas. Cada app do Django é um módulo de domínio:

| App | Entidades | Responsável por |
|---|---|---|
| `core` | `RegistroBase` (abstrata) | o que todos os módulos compartilham: modelo base, menu, `opcoes()` dos selects, layout e tema |
| `acesso` | `Usuario` | login, perfis (coordenador / formador) e a tela de usuários |
| `cadastros` | `Ciclo`, `Perseverante`, `Formador`, `Tema` | cadastros de base |
| `cronograma` | `Formacao`, `TrocaFormador`, `Compromisso` | agenda, escala, avisos, cobertura, carga, exportação; `Compromisso` é o que não é formação (frentes da igreja, feriados), em tabela própria para as regras da escala não o enxergarem |
| `presenca` | `Presenca` | presença em lote e frequência |
| `responsabilidades` | `Frente`, `AtribuicaoFrente`, `Ministerio`, `AtribuicaoMinisterio`, `Acompanhamento` | frentes e ministérios (0 ou mais) de cada formador por turma e acompanhamento dos perseverantes (quem é o responsável de quem) |
| `relatorios` | (nenhuma) | painel inicial e relatório de fechamento (Excel/PDF) |

Dentro de cada app de domínio (o `core` não tem camadas e o `relatorios` não tem `models.py`):

| Arquivo | Faz | Não faz |
|---|---|---|
| `views.py` | recebe a requisição, chama o serviço, devolve o template | decidir regra |
| `services.py` | regra de negócio | receber `request` ou consultar o banco |
| `repositories.py` | **único** lugar que usa o ORM (`Modelo.objects...`) | regra de negócio |
| `models.py` | entidades e restrições do banco | |

Um módulo usa outro pelo `services.py` dele, nunca pelo repositório.

**Direção da dependência:** `cadastros` não importa `responsabilidades`. A dependência vai só de `responsabilidades` para `cadastros` (o contrário causa importação circular). Quem precisa de dados dos dois, como as telas de cadastro, chama o serviço de `responsabilidades` na view.

## Regras que afetam o código

Os códigos aparecem nos comentários e nos testes.

| Código | Regra |
|---|---|
| RN001 | Regras de qualidade da escala (ex.: "formador já deu este tema") são **aviso, nunca bloqueio**: não viram constraint nem exceção. O serviço devolve os avisos junto com o registro já salvo. |
| RN002 | A formação não guarda o ciclo: ele vem da data. Por isso ciclos não se sobrepõem (`EXCLUDE` no banco). Formação sem data não tem turma e fica no quadro "Sem data" do cronograma. |
| RN005 / RN006 | Nada que possa ser calculado é armazenado: sem contadores nem campos de "total". |
| RN007 | Troca de formador é registrada como fato (`TrocaFormador`), não sobrescrita. |
| RN008 | Todo modelo herda de `RegistroBase` (`criado_em`, `atualizado_em`). |
| RN009 | Um perseverante tem no máximo um responsável aberto (`Acompanhamento` sem `fim`): restrição no banco. Trocar o responsável fecha o acompanhamento anterior e abre outro. |
| RN010 | Avisos de responsabilidades (perseverante sem responsável, formador sem frente etc.) são **aviso, nunca bloqueio**. É a RN001 aplicada a este módulo. |
| NFR001 | Gravação em lote (presença, responsabilidades) acontece dentro de `transaction.atomic()`. |
| NFM001 | A regra de negócio roda sem banco: o serviço não chama `full_clean()`, quem garante a restrição é o banco. |
| NFC002 | A exclusão a pedido do perseverante apaga o registro, as presenças e os acompanhamentos dele. |

- **Restrições estruturais ficam no modelo**, em `Meta.constraints` (`CheckConstraint`, `UniqueConstraint`, `ExclusionConstraint`). A tela só traduz o erro do banco numa mensagem amigável.
- **Nomes em português**, curtos e sem prefixo de tipo (`inicio`, `fim`, `situacao`, `formador`).

## Antes de cada commit

```bash
python manage.py check
python manage.py test
python manage.py makemigrations --check --dry-run   # nenhuma mudança de modelo sem migração
```

- Mudou um modelo: rode `makemigrations <app>`, **leia o arquivo gerado** e commite junto com o modelo.
- Migração que já está na `main` não se edita: para corrigir, crie uma nova.
- Esquema só muda por migração, nunca à mão no `psql`.
- Confira no `git status` que não entram `.env`, `.venv/`, dumps nem backups.

## Regras para agentes de IA

- Não rode comandos destrutivos (`rm -rf`, `DROP`, `git reset --hard`, `push --force`) sem confirmação.
- Não faça commit, push nem merge sem pedido explícito.
- Não leia nem exiba o conteúdo do `.env`.

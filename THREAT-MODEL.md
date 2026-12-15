# Threat model: FORMATECH
<!-- threat-model-format: 1 -->
<!-- RASCUNHO: escrito por um agente a partir do código. Os itens marcados (assumed) precisam de confirmação do dono. -->

## System
Aplicação Django 5.2 renderizada no servidor (sem API separada nem JavaScript de frontend) que organiza as formações de um grupo de oração: turmas (`Ciclo`), perseverantes, formadores, cronograma, presença, frentes e acompanhamento.
Roda com PostgreSQL; pode ser publicada na Vercel (`VERCEL` em `config/settings.py`) ou rodar local com Docker (assumed: uso interno de um grupo pequeno, exposto à internet atrás de HTTPS). Instância única, sem multi-tenant.
Não vão para produção: `*/tests/`, `.venv/`, `IDEIAS.md`, `DESIGN.md`, `PRODUCT.md`.

## Principals
- P1 Visitante anônimo: qualquer pessoa que alcance a URL. Controla: requisições HTTP sem sessão. Trusted for: nada, só a tela de login.
- P2 Formador: usuário com `perfil=formador`. Controla: GET/POST nas telas liberadas ao perfil e os parâmetros de URL. Trusted for: consultar e adicionar "nomes para GP", inclusive o WhatsApp deles (assumed: intencional); ver as turmas, a lista de perseverantes e a frequência da turma inteira; ver o próprio cronograma.
- P3 Coordenador: usuário com `perfil=coordenador`. Controla: todos os formulários. Trusted for: tudo no sistema, inclusive criar, desativar e excluir usuários.
- P4 Operador: quem configura `.env`, banco e deploy. Trusted for: tudo. Fora do escopo de ataque.

## Assets
- A1 Dados pessoais: dos perseverantes (nome, WhatsApp, observações, presença, responsável), dos nomes para GP (nome, WhatsApp, encontros, observações) e dos formadores (nome, especialidade). Vazamento, alteração ou exclusão fora do perfil.
- A2 Contas e senhas dos usuários (`acesso.Usuario`) e o registro de logins que falharam (`acesso.TentativaLogin`, com IP).
- A3 Integridade do cronograma, da escala e do histórico de trocas e de acompanhamento.
- A4 Arquivos exportados (Excel e PDF de fechamento, texto do cronograma): contêm dados de A1.

## Wanted
- W1 Um formador ou visitante executa ação reservada ao coordenador (gravar, excluir, criar usuário). Where: S1, S2, S3.
- W2 Um visitante acessa qualquer tela, exportação ou dado sem login. Where: S1, S2.
- W3 Um formador lê dados de perseverantes ou de outro formador além do que a tela dele deveria mostrar (assumed). Where: S2.
- W4 Escalada de perfil, ou tomada de conta (senha redefinida, sessão que sobrevive à desativação ou exclusão do usuário). Where: S1.
- W5 Injeção (SQL, template, cabeçalho, fórmula em planilha) por campo de texto livre que chega ao Excel, PDF ou texto exportado. Where: S4.
- W6 Configuração insegura em produção (`DEBUG`, `SECRET_KEY`, `ALLOWED_HOSTS`, cookies). Where: S5.

## Not wanted
(vazio: nenhuma decisão do dono registrada ainda)

## Validation
- V1 Um achado nomeia a requisição, o perfil que a envia e o caminho view → serviço → repositório até a operação.
- V2 Falta de checagem de perfil só conta se a view não tiver `coordenador_required`, `formador_required` ou `coordenador_para_gravar`, nem checar `request.user.is_coordenador` antes de ler ou gravar (como `cronograma/views.py` `historico`), e a rota existir em `*/urls.py`. Sem decorator e de propósito: `cadastros` `indicados` (o formador adiciona nome), `presenca` `frequencia` (consulta) e os redirecionamentos `cronograma` `cobertura` e `responsabilidades` `endereco_antigo`.
- V3 Teste de apoio: `python manage.py test` (usa PostgreSQL; a revisão não executa nada).

## Surfaces
### S1 Login, sessão e usuários
- paths: `acesso/**`, `config/settings.py`, `config/urls.py`
- reached by: P1, P3
- input: login e senha (em `/auth/login/` e em `/admin/login/`); formulários de usuário, perfil, ativo e redefinição de senha; `usuario_id` na URL; IP do cliente (`REMOTE_ADDR`, ou `X-Forwarded-For` na Vercel).
- invariants:
  - I1 Toda rota exige login, exceto as marcadas `@login_not_required`. Enforced: `config/settings.py` `LoginRequiredMiddleware`; `acesso/views.py` `login`.
  - I2 Criar, editar, redefinir senha e excluir usuário são só do coordenador. Enforced: `acesso/views.py` `coordenador_required`.
  - I3 O coordenador não remove o próprio perfil, não se desativa nem se exclui. Enforced: `acesso/services.py` `editar_usuario`, `excluir_usuario`.
  - I4 Logout só por POST. Enforced: `acesso/views.py` `logout` (`require_POST`).
  - I5 Em produção, cookies de sessão e CSRF são `Secure` e o HTTP redireciona para HTTPS. Enforced: `config/settings.py` `SESSION_COOKIE_SECURE`, `SECURE_SSL_REDIRECT`.
  - I17 Limite de tentativas: 5 falhas do mesmo login ou 20 do mesmo IP em 15 minutos bloqueiam o login, com a senha certa ou não, na tela do app e no `/admin/`. A mensagem de bloqueio é a mesma exista o login ou não. Acertar zera as falhas daquele login. Enforced: `config/settings.py` `AUTHENTICATION_BACKENDS`; `acesso/backends.py` `BackendComLimite`; `acesso/services.py` `login_bloqueado`.
  - I18 Senha nova (criar usuário, redefinir senha) tem no mínimo 8 caracteres, não é só número, não é comum e não parece com o login. Senhas anteriores à regra continuam valendo até serem trocadas. Enforced: `config/settings.py` `AUTH_PASSWORD_VALIDATORS`; `acesso/services.py` `_definir_senha`.
  - I19 Na Vercel, o primeiro IP do `X-Forwarded-For` é o do cliente, porque o proxy da Vercel reescreve o cabeçalho (assumed). Fora dela o cabeçalho é ignorado. Enforced: `acesso/backends.py` `ip_do_cliente`.
- sinks: `Usuario.set_password`, `login_django`, `authenticate`, exclusão de usuário, gravação em `TentativaLogin`.

### S2 Telas de consulta abertas aos dois perfis
- paths: `cadastros/views.py`, `presenca/views.py`, `cronograma/views.py`, `responsabilidades/**`
- reached by: P2, P3
- input: GET com `ciclo`, `responsavel`, `ordem`, `mes`, `busca`.
- invariants:
  - I6 Telas de gravação do coordenador usam `coordenador_required`; as de consulta e gravação mistas usam `coordenador_para_gravar` (GET livre, outros métodos só coordenador). Enforced: `acesso/decorators.py`.
  - I7 O filtro `?responsavel=meus` do formador só filtra a exibição. Todo perseverante da turma continua visível com `?responsavel=todos` (assumed: intencional). Enforced: `cadastros/views.py` `_com_responsavel`; `presenca/views.py` `_filtrar_por_responsavel`.
  - I8 A ordenação por `?ordem=` só aceita colunas da lista branca. Enforced: `core/ordenacao.py` `ordenar`.
- sinks: ORM nos `repositories.py`; templates.

### S3 Gravação em lote e desfazer
- paths: `core/desfazer.py`, `cronograma/views.py`, `responsabilidades/views.py`, `cadastros/views.py`
- reached by: P3
- input: listas de ids (`ids`, `formador_*`), `desfazer_acao`; edição automática da linha de nomes para GP (POST com `X-Autosalvar: 1`, responde JSON); "Tornar perseverante" (`tornar_perseverante`).
- invariants:
  - I9 Gravação em lote roda em `transaction.atomic()` (NFR001). Enforced: `*/services.py`.
  - I10 Toda rota que muda estado é POST com CSRF. Enforced: `require_POST`, `CsrfViewMiddleware`.
  - I11 Desfazer age só sobre o que a sessão de quem pede registrou: o registro fica na sessão do servidor (no banco), com token aleatório de 128 bits, uso único e validade de 10 minutos. Enforced: `core/desfazer.py` `oferecer`, `consumir`.
- sinks: `Model.objects.filter(pk__in=...)`, exclusão em lote (`excluir_perseverante`, `excluir_indicados`).

### S4 Exportações
- paths: `relatorios/**`, `cronograma/views.py`
- reached by: P3
- input: `ciclo` e mês; texto livre de nomes e títulos que vai para Excel, PDF e texto.
- invariants:
  - I12 Excel, PDF e exportação do cronograma são só do coordenador. Enforced: `relatorios/views.py`, `cronograma/views.py` `coordenador_required`.
  - I13 Texto livre não vira fórmula nem marcação no arquivo exportado. Enforced: `relatorios/exportacao.py` (`data_type = "s"` em toda célula de texto da planilha; `escape()` em todo texto do PDF); teste em `relatorios/tests/test_relatorio.py` com `=1+1`.
- sinks: `openpyxl`, ReportLab, `HttpResponse` com cabeçalho `Content-Disposition`.

### S5 Configuração e implantação
- paths: `config/**`, `docker-compose.yml`, `requirements.txt`
- reached by: P4
- input: variáveis de ambiente.
- invariants:
  - I14 `SECRET_KEY` só tem valor padrão com `DEBUG` ligado. Enforced: `config/settings.py`.
  - I15 `DEBUG` é falso por padrão. Enforced: `config/settings.py`.
  - I16 `/admin/` do Django está exposto; só entra usuário com `is_staff` (o `createsuperuser` liga; a tela de usuários do app não liga). O login do admin passa pelo mesmo limite de tentativas (I17). Enforced: `config/urls.py`; `django.contrib.admin`.
  - I20 Na Vercel, `CSRF_TRUSTED_ORIGINS` aceita qualquer `https://*.vercel.app` e `ALLOWED_HOSTS` qualquer `.vercel.app`. O token CSRF continua exigido; trocar pelo endereço exato do app é melhoria pendente. Enforced: `config/settings.py` `NA_VERCEL`.

## Global invariants
- G1 Regras de qualidade da escala são aviso, nunca bloqueio (RN001, RN010); isso não é falha de segurança.
- G2 A exclusão a pedido do perseverante apaga registro, presenças e acompanhamentos (NFC002). Enforced: `cadastros/services.py`.

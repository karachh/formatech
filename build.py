"""Passo extra do build na Vercel ([tool.vercel.scripts] no pyproject.toml).

Roda depois de instalar as dependências e antes de o deploy entrar no ar. Só em produção:
aplica as migrações e faz a carga inicial de frentes e ministérios (só se a tabela estiver
vazia). Se algo falhar, o build falha e o site continua na versão anterior.
"""
import os
import subprocess
import sys

# A integração do Neon pode criar a variável com o prefixo do projeto.
CONEXAO_DIRETA = ("DATABASE_URL_UNPOOLED", "FORMATECH_DATABASE_URL_UNPOOLED")


def comandos(ambiente):
    """Os comandos do manage.py para este ambiente da Vercel (VERCEL_ENV); fora da produção, nenhum."""
    if ambiente.get("VERCEL_ENV") != "production":
        return []
    return [
        ["migrate", "--noinput"],
        ["carregar_frentes", "--se-vazio"],
        ["carregar_ministerios", "--se-vazio"],
    ]


def conexao_direta(ambiente):
    """A URL sem pooler, pelo primeiro nome de CONEXAO_DIRETA que existir; senão, None."""
    return next((ambiente[nome] for nome in CONEXAO_DIRETA if ambiente.get(nome)), None)


def main():
    ambiente = dict(os.environ)
    lista = comandos(ambiente)
    if not lista:
        print(f"build.py: ambiente {ambiente.get('VERCEL_ENV') or 'local'}, banco não mexido.")
        return
    # Migração pela conexão direta: o Neon recomenda não migrar pelo pooler.
    direta = conexao_direta(ambiente)
    if direta:
        ambiente["DATABASE_URL"] = direta
    else:
        print("build.py: sem conexão direta, migrando pela DATABASE_URL.")
    for argumentos in lista:
        print(f"build.py: manage.py {' '.join(argumentos)}", flush=True)
        subprocess.run([sys.executable, "manage.py", *argumentos], env=ambiente, check=True)


if __name__ == "__main__":
    main()

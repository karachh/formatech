// Formulário que salva sozinho: <form data-autosalvar> e campos ligados a ele (atributo form="").
// Sem JS, o botão [data-autosalvar-botao] envia o formulário normalmente.
// Com JS, cada mudança envia a linha em segundo plano e o botão some.
(function () {
  var filas = new WeakMap(); // um envio por vez por formulário, na ordem das mudanças

  function status(form, texto, erro) {
    var alvo = document.querySelector('[data-autosalvar-status="' + form.id + '"]');
    if (!alvo) return;
    alvo.textContent = texto;
    alvo.classList.toggle("erro", !!erro);
  }

  function enviar(form) {
    var dados = new FormData(form); // inclui os campos de fora com form="id"
    status(form, "Salvando…");
    return fetch(form.action, {
      method: "POST",
      body: dados,
      headers: { "X-Autosalvar": "1" },
      credentials: "same-origin",
    })
      .then(function (resposta) {
        // Sessão expirada: o servidor manda para o login, e tentar de novo não adianta.
        if (resposta.redirected) return { ok: false, erro: "Sua sessão expirou: recarregue a página e entre de novo." };
        return resposta.json().catch(function () { return { ok: false }; });
      })
      .then(function (r) { status(form, r.ok ? "Salvo" : r.erro || "Não salvou. Tente de novo.", !r.ok); })
      .catch(function () { status(form, "Sem conexão: não salvou.", true); });
  }

  function salvar(form) {
    var anterior = filas.get(form) || Promise.resolve();
    filas.set(form, anterior.then(function () { return enviar(form); }));
  }

  document.querySelectorAll("form[data-autosalvar]").forEach(function (form) {
    form.addEventListener("submit", function (evento) {
      evento.preventDefault();
      salvar(form);
    });
  });
  document.querySelectorAll("[data-autosalvar-botao]").forEach(function (botao) { botao.hidden = true; });

  // Caixa salva no toque; texto salva ao sair do campo (o "change" só dispara aí).
  document.addEventListener("change", function (evento) {
    var form = evento.target.form;
    if (form && form.hasAttribute("data-autosalvar")) salvar(form);
  });
})();

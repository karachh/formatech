// Botão sol/lua: alterna o tema e guarda a escolha no navegador. O padrão é o escuro (base.html).
(function () {
  var raiz = document.documentElement;

  function aplicar(escuro) {
    if (escuro) raiz.dataset.tema = "escuro";
    else delete raiz.dataset.tema;
    document.querySelectorAll("[data-alternar-tema]").forEach(function (botao) {
      botao.setAttribute("aria-pressed", escuro ? "true" : "false");
      var rotulo = botao.querySelector(".rotulo");
      if (rotulo) rotulo.textContent = escuro ? "Tema claro" : "Tema escuro";
      botao.setAttribute("aria-label", escuro ? "Usar tema claro" : "Usar tema escuro");
    });
  }

  aplicar(raiz.dataset.tema === "escuro");

  document.querySelectorAll("[data-alternar-tema]").forEach(function (botao) {
    botao.addEventListener("click", function () {
      var escuro = raiz.dataset.tema !== "escuro";
      aplicar(escuro);
      try { localStorage.setItem("formatech-tema", escuro ? "escuro" : "claro"); } catch (e) {}
    });
  });
})();

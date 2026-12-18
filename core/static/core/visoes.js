// Switch de visões (.visoes): a pílula desliza até a aba clicada enquanto a página nova carrega.
// Sem JS, cada aba continua sendo um link comum.
(function () {
  function posicionar(nav, link) {
    nav.style.setProperty("--pilula-x", link.offsetLeft + "px");
    nav.style.setProperty("--pilula-w", link.offsetWidth + "px");
  }

  document.querySelectorAll(".visoes").forEach(function (nav) {
    var inicial = nav.querySelector("a[aria-current]");
    if (!inicial) return;
    posicionar(nav, inicial);
    nav.classList.add("com-pilula");

    // Fonte que termina de carregar ou tela que muda de largura mexe no tamanho das abas.
    new ResizeObserver(function () {
      var atual = nav.querySelector("a[aria-current]");
      if (atual) posicionar(nav, atual);
    }).observe(nav);

    nav.addEventListener("click", function (evento) {
      var link = evento.target.closest("a");
      if (!link || link.hasAttribute("aria-current")) return;
      if (evento.button !== 0 || evento.ctrlKey || evento.metaKey || evento.shiftKey || evento.altKey) return;
      try { sessionStorage.setItem("formatech-troca-visao", "1"); } catch (e) {}
      nav.querySelector("a[aria-current]").removeAttribute("aria-current");
      link.setAttribute("aria-current", "page");
      posicionar(nav, link);
    });

    // Voltando pelo histórico (página restaurada do cache), a pílula volta para a aba desta página.
    window.addEventListener("pageshow", function (evento) {
      if (!evento.persisted) return;
      var atual = nav.querySelector("a[aria-current]");
      if (atual === inicial) return;
      if (atual) atual.removeAttribute("aria-current");
      inicial.setAttribute("aria-current", "page");
      posicionar(nav, inicial);
    });
  });
})();

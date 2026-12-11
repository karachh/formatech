// Atalhos de teclado. A página funciona igual sem eles: cada atalho só aciona um botão,
// campo ou link que já está na tela.
//   N        clica no primeiro [data-atalho="novo"]
//   /        foca o primeiro [data-atalho="busca"] (ou o primeiro campo de form.filtro)
//   G + X    segue o link do menu com data-atalho-ir="x"
//   ?        abre a ajuda (#dlg-atalhos)
(function () {
  var esperandoIr = false;
  var relogio = null;

  function digitando(alvo) {
    if (!alvo || !alvo.closest) return false;
    return Boolean(alvo.closest("input, textarea, select, [contenteditable=''], [contenteditable='true']"));
  }

  function visivel(el) {
    return el && el.getClientRects().length > 0;
  }

  function primeiroVisivel(seletor) {
    var lista = document.querySelectorAll(seletor);
    for (var i = 0; i < lista.length; i++) if (visivel(lista[i])) return lista[i];
    return null;
  }

  function cancelarIr() {
    esperandoIr = false;
    clearTimeout(relogio);
  }

  document.addEventListener("keydown", function (evento) {
    if (evento.defaultPrevented || evento.ctrlKey || evento.altKey || evento.metaKey) return;
    if (digitando(evento.target)) return;
    if (document.querySelector("dialog[open]")) return; // com janela aberta, só o Esc nativo vale

    var tecla = evento.key.toLowerCase();

    if (esperandoIr) {
      cancelarIr();
      var link = primeiroVisivel('[data-atalho-ir="' + tecla.replace(/["\\]/g, "") + '"]')
        || document.querySelector('[data-atalho-ir="' + tecla.replace(/["\\]/g, "") + '"]');
      if (link) { evento.preventDefault(); link.click(); }
      return;
    }

    if (tecla === "g") {
      esperandoIr = true;
      relogio = setTimeout(cancelarIr, 1200);
      return;
    }
    if (tecla === "n") {
      var novo = primeiroVisivel('[data-atalho="novo"]');
      if (novo) { evento.preventDefault(); novo.click(); }
      return;
    }
    if (tecla === "/") {
      var busca = primeiroVisivel('[data-atalho="busca"]')
        || primeiroVisivel("form.filtro input:not([type=hidden]), form.filtro select");
      if (busca) { evento.preventDefault(); busca.focus(); }
      return;
    }
    if (evento.key === "?") {
      var ajuda = document.getElementById("dlg-atalhos");
      if (ajuda && !ajuda.open) { evento.preventDefault(); ajuda.showModal(); }
    }
  });
})();

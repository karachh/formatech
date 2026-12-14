// Filtros só de seleção (data-filtro-auto): trocar a opção já filtra, e o botão some.
// Sem JS, o botão continua e o formulário funciona do jeito de sempre.
(function () {
  document.querySelectorAll("form[data-filtro-auto]").forEach(function (form) {
    form.querySelectorAll("[data-filtro-botao]").forEach(function (botao) { botao.hidden = true; });
    form.addEventListener("change", function (evento) {
      if (evento.target.matches("select")) form.requestSubmit();
    });
  });
})();

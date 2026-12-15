// Grade formador x frente/ministério (responsabilidades/_grade.html).
// O servidor já manda a coluna sem ninguém marcada (.sem-responsavel).
// Com JS, cada caixa marcada ou desmarcada atualiza a contagem e o destaque
// na hora, porque o autosalvar.js salva sem recarregar a página.
(function () {
  function total(n) {
    return n === 0 ? "Sem responsável" : n === 1 ? "1 formador" : n + " formadores";
  }

  function atualizar(tabela) {
    tabela.querySelectorAll("thead th[data-coluna]").forEach(function (cabeca) {
      var celulas = tabela.querySelectorAll('tbody td[data-coluna="' + cabeca.dataset.coluna + '"]');
      var marcadas = 0;
      celulas.forEach(function (celula) { if (celula.querySelector("input:checked")) marcadas++; });
      var vazia = marcadas === 0;
      cabeca.classList.toggle("sem-responsavel", vazia);
      celulas.forEach(function (celula) { celula.classList.toggle("sem-responsavel", vazia); });
      cabeca.querySelector("[data-grade-total]").textContent = total(marcadas);
    });
  }

  document.querySelectorAll("table[data-grade]").forEach(function (tabela) {
    tabela.addEventListener("change", function () { atualizar(tabela); });
  });
})();

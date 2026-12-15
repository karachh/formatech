// Grade formador x frente/ministério (responsabilidades/_grade.html).
// O servidor já manda a coluna sem ninguém marcada (.sem-responsavel) e o resumo.
// Com JS, cada caixa marcada ou desmarcada atualiza a contagem, o destaque e o resumo
// na hora, porque o autosalvar.js salva sem recarregar a página.
(function () {
  function total(n) {
    return n === 0 ? "Sem responsável" : n === 1 ? "1 formador" : n + " formadores";
  }

  function atualizar(tabela, resumo) {
    var vazias = [];
    tabela.querySelectorAll("thead th[data-coluna]").forEach(function (cabeca) {
      var celulas = tabela.querySelectorAll('tbody td[data-coluna="' + cabeca.dataset.coluna + '"]');
      var marcadas = 0;
      celulas.forEach(function (celula) { if (celula.querySelector("input:checked")) marcadas++; });
      var vazia = marcadas === 0;
      cabeca.classList.toggle("sem-responsavel", vazia);
      celulas.forEach(function (celula) { celula.classList.toggle("sem-responsavel", vazia); });
      cabeca.querySelector("[data-grade-total]").textContent = total(marcadas);
      if (vazia) vazias.push(cabeca.querySelector(".grade-nome").textContent.trim());
    });
    if (!resumo) return;
    var texto = resumo.querySelector("[data-grade-resumo-texto]");
    texto.textContent = "";
    if (vazias.length) {
      var lista = document.createElement("strong");
      lista.textContent = vazias.join(", ");
      texto.append(resumo.dataset.rotulo + ": ", lista);
    } else {
      texto.textContent = resumo.dataset.completo;
    }
    resumo.classList.toggle("pendente", vazias.length > 0);
  }

  document.querySelectorAll("table[data-grade]").forEach(function (tabela) {
    var rolo = tabela.closest(".tabela-rolo");
    var topo = rolo && rolo.previousElementSibling;
    var resumo = topo && topo.querySelector("[data-grade-resumo]");
    tabela.addEventListener("change", function () { atualizar(tabela, resumo); });
  });
})();

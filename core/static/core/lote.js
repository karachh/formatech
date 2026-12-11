// Seleção em lote nas tabelas (uso em core/README-componentes.md).
// Sem JS, a barra de ações fica sempre visível e o formulário é enviado normalmente.
// Com JS, a barra só aparece quando há linha marcada e mostra quantas são.
(function () {
  var confirmacao = document.getElementById("dlg-confirmar");
  var pendente = null; // botão que espera a confirmação

  function itens(form) {
    return Array.prototype.slice.call(form.querySelectorAll('input[type="checkbox"][name="ids"]'));
  }

  function atualizar(form) {
    var caixas = itens(form);
    var marcadas = caixas.filter(function (c) { return c.checked; }).length;
    var barra = form.querySelector(".barra-lote");
    var todos = form.querySelector("[data-lote-todos]");

    caixas.forEach(function (c) {
      var linha = c.closest("tr");
      if (linha) linha.classList.toggle("selecionada", c.checked);
    });
    if (todos) {
      todos.checked = caixas.length > 0 && marcadas === caixas.length;
      todos.indeterminate = marcadas > 0 && marcadas < caixas.length;
    }
    if (barra) {
      barra.hidden = marcadas === 0;
      var contagem = barra.querySelector("[data-lote-contagem]");
      if (contagem) contagem.textContent = marcadas === 1 ? "1 selecionado" : marcadas + " selecionados";
    }
    form.dataset.loteMarcadas = marcadas;
  }

  function limpar(form) {
    itens(form).forEach(function (c) { c.checked = false; });
    atualizar(form);
  }

  document.querySelectorAll("form[data-lote]").forEach(function (form) {
    var ultima = null;

    form.addEventListener("click", function (evento) {
      var caixa = evento.target.closest('input[type="checkbox"][name="ids"]');
      if (!caixa) return;
      // Shift + clique marca o intervalo desde a última caixa clicada.
      if (evento.shiftKey && ultima && ultima !== caixa) {
        var lista = itens(form);
        var a = lista.indexOf(ultima), b = lista.indexOf(caixa);
        lista.slice(Math.min(a, b), Math.max(a, b) + 1).forEach(function (c) { c.checked = caixa.checked; });
      }
      ultima = caixa;
    });

    form.addEventListener("change", function (evento) {
      if (evento.target.matches("[data-lote-todos]")) {
        itens(form).forEach(function (c) { c.checked = evento.target.checked; });
      }
      atualizar(form);
    });

    var cancelar = form.querySelector("[data-lote-limpar]");
    if (cancelar) cancelar.addEventListener("click", function () { limpar(form); });

    atualizar(form);
  });

  document.addEventListener("keydown", function (evento) {
    if (evento.key !== "Escape" || document.querySelector("dialog[open]")) return;
    document.querySelectorAll("form[data-lote]").forEach(function (form) {
      if (Number(form.dataset.loteMarcadas) > 0) limpar(form);
    });
  });

  // Ação destrutiva: pede confirmação num <dialog> antes de enviar (nunca window.confirm).
  document.addEventListener("click", function (evento) {
    var botao = evento.target.closest("button[data-confirmar]");
    if (!botao || !confirmacao || !botao.form) return;
    evento.preventDefault();
    var n = botao.form.dataset.loteMarcadas || "";
    confirmacao.querySelector("[data-confirmar-texto]").textContent = botao.dataset.confirmar.replace("{n}", n);
    confirmacao.querySelector("[data-confirmar-sim]").textContent = botao.dataset.confirmarRotulo || "Confirmar";
    pendente = botao;
    confirmacao.showModal();
  });

  if (confirmacao) {
    confirmacao.querySelector("[data-confirmar-sim]").addEventListener("click", function () {
      var botao = pendente;
      pendente = null;
      confirmacao.close();
      if (botao) botao.form.requestSubmit(botao);
    });
    confirmacao.addEventListener("close", function () { pendente = null; });
  }
})();

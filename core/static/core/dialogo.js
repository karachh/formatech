// Pop-up de cadastro (<dialog>). Os botões usam command/commandfor, que o navegador já entende;
// este script cobre navegadores mais antigos e reabre o pop-up quando o formulário volta com erro.
(function () {
  var nativo = "commandForElement" in HTMLButtonElement.prototype;

  if (!nativo) {
    document.querySelectorAll("button[commandfor]").forEach(function (botao) {
      botao.addEventListener("click", function () {
        var dialogo = document.getElementById(botao.getAttribute("commandfor"));
        if (!dialogo) return;
        var comando = botao.getAttribute("command");
        if (comando === "show-modal" && !dialogo.open) dialogo.showModal();
        else if (comando === "close") dialogo.close();
      });
    });
  }

  document.querySelectorAll("dialog[data-aberto]").forEach(function (dialogo) {
    if (!dialogo.open) dialogo.showModal();
  });
})();

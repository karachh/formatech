// Edição na própria linha da tabela (uso em core/README-componentes.md).
// Sem JS, o "Editar" é um link comum para a página de edição.
// Com JS, ele troca a linha pelo formulário que vem logo abaixo dela, já no HTML.
(function () {
  var aberta = null; // { leitura, edicao }

  function formDe(leitura) {
    var proxima = leitura.nextElementSibling;
    return proxima && proxima.hasAttribute("data-linha-form") ? proxima : null;
  }

  function fechar(foco) {
    if (!aberta) return;
    var form = aberta.edicao.querySelector("form");
    if (form) form.reset();
    aberta.edicao.hidden = true;
    aberta.leitura.hidden = false;
    var botao = aberta.leitura.querySelector("[data-linha-editar]");
    aberta = null;
    if (foco && botao) botao.focus();
  }

  function abrir(leitura, edicao) {
    fechar(false);
    leitura.hidden = true;
    edicao.hidden = false;
    aberta = { leitura: leitura, edicao: edicao };
    var campo = edicao.querySelector("input:not([type=hidden]), select, textarea");
    if (campo) campo.focus();
  }

  document.addEventListener("click", function (evento) {
    var editar = evento.target.closest("[data-linha-editar]");
    if (editar) {
      var leitura = editar.closest("tr[data-linha]");
      var edicao = leitura && formDe(leitura);
      if (!edicao) return; // sem formulário na linha: segue o link
      evento.preventDefault();
      abrir(leitura, edicao);
      return;
    }
    if (evento.target.closest("[data-linha-cancelar]")) {
      evento.preventDefault();
      fechar(true);
    }
  });

  document.addEventListener("keydown", function (evento) {
    if (evento.key === "Escape" && aberta && aberta.edicao.contains(document.activeElement)) {
      evento.preventDefault();
      fechar(true);
    }
  });

  // O formulário voltou do servidor com erro: reabre a linha que estava sendo editada.
  var comErro = document.querySelector("tr[data-linha-form][data-aberto]");
  if (comErro && comErro.previousElementSibling && comErro.previousElementSibling.hasAttribute("data-linha")) {
    abrir(comErro.previousElementSibling, comErro);
  }
})();

// Lançar presença: resumo ao vivo e os botões "Marcar todos presentes" / "Limpar marcações".
// Sem JS, o resumo mostra o que a tela abriu marcado, "Limpar" é um reset nativo do
// formulário e "Marcar todos presentes" fica escondido.
(function () {
  var form = document.querySelector("form[data-presenca]");
  if (!form) return;
  var saida = form.querySelector("[data-presenca-resumo]");
  var rotulos = {
    presente: ["presente", "presentes"],
    ausente: ["ausente", "ausentes"],
    justificado: ["justificado", "justificados"]
  };

  // O mesmo texto de presenca.services.resumo_da_presenca.
  function atualizar() {
    var contagem = { presente: 0, ausente: 0, justificado: 0 };
    form.querySelectorAll('input[type="radio"]:checked').forEach(function (r) {
      if (r.value in contagem) contagem[r.value] += 1;
    });
    if (saida) {
      saida.textContent = Object.keys(rotulos).map(function (s) {
        return contagem[s] + " " + rotulos[s][contagem[s] === 1 ? 0 : 1];
      }).join(" · ");
    }
  }

  var todos = form.querySelector("[data-presenca-todos]");
  if (todos) {
    todos.hidden = false;
    todos.addEventListener("click", function () {
      form.querySelectorAll('input[type="radio"][value="presente"]').forEach(function (r) { r.checked = true; });
      atualizar();
    });
  }

  form.addEventListener("change", atualizar);
  // O evento reset dispara antes de o navegador desfazer as marcações.
  form.addEventListener("reset", function () { setTimeout(atualizar, 0); });
  atualizar();
})();

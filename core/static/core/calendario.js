// Calendário (cronograma/_calendario.html): trocar de mês sem mudar a URL.
// As setas, o "Voltar para hoje" e o seletor de mês buscam a página do mês pedido e trocam só
// os blocos data-troca-mes (o calendário e os cartões). Sem JS, são links e um form GET comuns.
(function () {
  function trocarMes(url, foco) {
    fetch(url, { headers: { "X-Requested-With": "fetch" } })
      .then(function (resposta) {
        if (!resposta.ok) throw new Error(resposta.status);
        return resposta.text();
      })
      .then(function (html) {
        var nova = new DOMParser().parseFromString(html, "text/html");
        document.querySelectorAll("[data-troca-mes][id]").forEach(function (bloco) {
          var substituto = nova.getElementById(bloco.id);
          if (substituto) bloco.replaceWith(document.adoptNode(substituto));
        });
        // O foco volta para o mesmo controle; se ele sumiu (ex.: "Voltar para hoje"), vai para o título do mês.
        var calendario = document.querySelector("[data-calendario]");
        if (!calendario) return;
        var alvo = (foco && calendario.querySelector('[data-mes-link="' + foco + '"]')) || calendario.querySelector(".cal-mes-btn");
        if (alvo) alvo.focus();
      })
      .catch(function () { window.location.href = url; });
  }

  document.addEventListener("click", function (evento) {
    if (evento.button !== 0 || evento.ctrlKey || evento.metaKey || evento.shiftKey) return;
    var link = evento.target.closest("[data-calendario] [data-mes-link]");
    if (link) {
      evento.preventDefault();
      trocarMes(link.href, link.dataset.mesLink);
      return;
    }

    // Setas do ano no seletor de mês: trocam o ano dos botões dos meses sem sair da tela.
    var seta = evento.target.closest("[data-seletor-mes] [data-passo]");
    if (!seta) return;
    evento.preventDefault();
    var form = seta.closest("[data-seletor-mes]");
    var ano = Number(form.dataset.anoMostrado || form.dataset.ano) + Number(seta.dataset.passo);
    form.dataset.anoMostrado = ano;
    form.querySelector("[data-ano-texto]").textContent = ano;
    form.querySelectorAll("button[data-mes]").forEach(function (botao) {
      botao.value = ano + "-" + botao.dataset.mes;
      var atual = String(ano) === form.dataset.ano && botao.dataset.mes === form.dataset.mes;
      if (atual) botao.setAttribute("aria-current", "date");
      else botao.removeAttribute("aria-current");
    });
  });

  // Seletor de mês: o botão do mês escolhido vai junto na consulta (name="mes").
  document.addEventListener("submit", function (evento) {
    var form = evento.target.closest("[data-seletor-mes]");
    if (!form) return;
    evento.preventDefault();
    var dados = new FormData(form, evento.submitter);
    var url = new URL(form.action, window.location.href);
    url.search = new URLSearchParams(dados).toString();
    url.hash = "";
    if (form.matches(":popover-open")) form.hidePopover();
    trocarMes(url.href);
  });
})();

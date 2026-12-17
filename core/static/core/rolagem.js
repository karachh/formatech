// Área que rola de lado ([data-rolagem] em volta de [data-rolagem-area], ex.: o quadro de responsabilidades).
// Sem JS, é só a barra de rolagem. Com JS, a borda com mais conteúdo esmaece, setas acima da área rolam
// para os lados, e a posição volta depois de mover alguém (a página recarrega na mesma tela).
(function () {
  var CHAVE = "formatech-rolagem-lateral";

  function seta(lado, rotulo) {
    var botao = document.createElement("button");
    botao.type = "button";
    botao.className = "cal-seta rolar-" + lado;
    botao.innerHTML = '<svg class="i" aria-hidden="true"><use href="#i-' + (lado === "esq" ? "anterior" : "proximo") + '"/></svg>'
      + '<span class="so-leitor">' + rotulo + "</span>";
    return botao;
  }

  var salva = null;
  try {
    salva = JSON.parse(sessionStorage.getItem(CHAVE) || "null");
    sessionStorage.removeItem(CHAVE);
  } catch (e) {}

  document.querySelectorAll("[data-rolagem]").forEach(function (moldura, indice) {
    var area = moldura.querySelector("[data-rolagem-area]");
    if (!area) return;
    var esq = seta("esq", "Ver as colunas da esquerda");
    var dir = seta("dir", "Ver mais colunas à direita");
    var nav = document.createElement("div");
    nav.className = "rolar-nav";
    nav.hidden = true;
    nav.append(esq, dir);
    moldura.insertBefore(nav, area);

    function atualizar() {
      var temEsq = area.scrollLeft > 1;
      var temDir = area.scrollLeft + area.clientWidth < area.scrollWidth - 1;
      moldura.classList.toggle("tem-esq", temEsq);
      moldura.classList.toggle("tem-dir", temDir);
      esq.disabled = !temEsq;
      dir.disabled = !temDir;
      nav.hidden = !temEsq && !temDir;
    }

    function rolar(sentido) {
      area.scrollBy({ left: sentido * area.clientWidth * 0.8, behavior: "smooth" });
    }
    esq.addEventListener("click", function () { rolar(-1); });
    dir.addEventListener("click", function () { rolar(1); });

    if (salva && salva.endereco === location.pathname + location.search && salva.indice === indice) area.scrollLeft = salva.x;
    area.addEventListener("scroll", atualizar, { passive: true });
    new ResizeObserver(atualizar).observe(area);
    atualizar();

    window.addEventListener("pagehide", function () {
      if (!area.scrollLeft) return;
      try { sessionStorage.setItem(CHAVE, JSON.stringify({ endereco: location.pathname + location.search, indice: indice, x: area.scrollLeft })); } catch (e) {}
    });
  });
})();

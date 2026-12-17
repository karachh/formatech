// Arrastar cartões entre áreas (uso em core/README-componentes.md).
// Sem JS, os cartões e as áreas são só HTML: o seletor e a barra de lote de cada tela fazem a mudança.
// Com JS e mouse, soltar um cartão numa área preenche "ids" e "destino" e envia o form [data-arrastar-form].
// Em tela de toque não liga: lá o seletor e o lote continuam sendo o jeito de mover.
(function () {
  var CHAVE_ROLAGEM = "formatech-rolagem";
  var LIMIAR = 5; // px: menos que isso é clique, não arrasto
  var BORDA = 48; // px da borda da janela em que a página rola sozinha
  var INTERATIVOS = "input, select, textarea, button, a, label, summary, [contenteditable]";

  // Volta à rolagem de antes do envio (a resposta é um redirect para a mesma tela).
  try {
    var salva = JSON.parse(sessionStorage.getItem(CHAVE_ROLAGEM) || "null");
    sessionStorage.removeItem(CHAVE_ROLAGEM);
    if (salva && salva.caminho === location.pathname) window.scrollTo(salva.x, salva.y);
  } catch (e) {}

  if (!window.matchMedia || !window.matchMedia("(pointer: fine)").matches) return;

  var atual = null; // o arrasto em andamento (ou o clique que ainda pode virar arrasto)
  var fimDoArrasto = -Infinity; // o "click" logo depois de soltar não pode abrir nada no cartão

  function marcados(container, cartao) {
    var caixa = cartao.querySelector('input[type="checkbox"][name="ids"]');
    if (!caixa || !caixa.checked || !caixa.closest("form[data-lote]")) return [cartao];
    return Array.prototype.filter.call(container.querySelectorAll("[data-arrastavel]"), function (c) {
      var outra = c.querySelector('input[type="checkbox"][name="ids"]');
      return outra && outra.checked;
    });
  }

  // Cartões que de fato mudam ao soltar nesta área (os que já estão nela ficam de fora).
  function quemMuda(cartoes, area) {
    var destino = area.dataset.destino;
    return cartoes.filter(function (c) { return c.dataset.origem !== destino; });
  }

  function areaSob(x, y) {
    var el = document.elementFromPoint(x, y);
    var area = el && el.closest("[data-solta]");
    return area && atual.container.contains(area) ? area : null;
  }

  function criarFantasma() {
    var base = atual.cartao;
    var caixa = base.getBoundingClientRect();
    var fantasma = base.cloneNode(true);
    fantasma.removeAttribute("id");
    fantasma.querySelectorAll("[id]").forEach(function (el) { el.removeAttribute("id"); });
    fantasma.classList.add("arrastar-fantasma");
    fantasma.setAttribute("aria-hidden", "true");
    fantasma.style.width = caixa.width + "px";
    if (atual.cartoes.length > 1) {
      var conta = document.createElement("span");
      conta.className = "arrastar-conta";
      conta.textContent = atual.cartoes.length;
      fantasma.appendChild(conta);
    }
    atual.dx = atual.x0 - caixa.left;
    atual.dy = atual.y0 - caixa.top;
    document.body.appendChild(fantasma);
    return fantasma;
  }

  function moverFantasma(x, y) {
    atual.fantasma.style.transform = "translate(" + (x - atual.dx) + "px," + (y - atual.dy) + "px)";
  }

  function marcarAlvo(area) {
    if (atual.alvo === area) return;
    if (atual.alvo) atual.alvo.classList.remove("solta-alvo");
    atual.alvo = area && quemMuda(atual.cartoes, area).length ? area : null;
    if (atual.alvo) atual.alvo.classList.add("solta-alvo");
  }

  function iniciar() {
    atual.arrastando = true;
    atual.cartoes = marcados(atual.container, atual.cartao);
    atual.cartoes.forEach(function (c) { c.classList.add("arrastando"); });
    document.documentElement.classList.add("arrastar-ativo");
    var selecao = window.getSelection && window.getSelection();
    if (selecao) selecao.removeAllRanges();
    atual.fantasma = criarFantasma();
  }

  // Encerra o arrasto (ou o clique) e devolve como ele estava.
  function terminar() {
    var fim = atual;
    atual = null;
    if (!fim) return null;
    cancelAnimationFrame(fim.quadro);
    if (fim.arrastando) {
      fim.cartoes.forEach(function (c) { c.classList.remove("arrastando"); });
      if (fim.alvo) fim.alvo.classList.remove("solta-alvo");
      if (fim.fantasma) fim.fantasma.remove();
      document.documentElement.classList.remove("arrastar-ativo");
      fimDoArrasto = performance.now();
    }
    return fim;
  }

  function enviar(form, ids, destino) {
    var campoIds = form.querySelector('input[name="ids"]');
    var campoDestino = form.querySelector('input[name="destino"]');
    if (!campoIds || !campoDestino) return;
    // Um campo "ids" por cartão, como na barra de lote: a view lê request.POST.getlist("ids").
    form.querySelectorAll('input[name="ids"][data-arrastar-extra]').forEach(function (el) { el.remove(); });
    campoIds.value = ids[0];
    ids.slice(1).forEach(function (id) {
      var extra = campoIds.cloneNode();
      extra.value = id;
      extra.setAttribute("data-arrastar-extra", "");
      campoIds.after(extra);
    });
    campoDestino.value = destino;
    try {
      sessionStorage.setItem(CHAVE_ROLAGEM, JSON.stringify({ caminho: location.pathname, x: window.scrollX, y: window.scrollY }));
    } catch (e) {}
    if (form.requestSubmit) form.requestSubmit(); else form.submit();
  }

  // Perto da borda de cima ou de baixo, a página rola sozinha enquanto o cartão é segurado;
  // perto da borda esquerda ou direita de uma área que rola de lado (rolagem.js), é ela que rola.
  function rolarNaBorda() {
    if (!atual || !atual.arrastando) return;
    var passo = 0;
    if (atual.y < BORDA) passo = -Math.ceil((BORDA - atual.y) / 4);
    else if (atual.y > window.innerHeight - BORDA) passo = Math.ceil((atual.y - (window.innerHeight - BORDA)) / 4);
    if (passo) window.scrollBy(0, passo);
    var lateral = atual.container.querySelector("[data-rolagem-area]");
    var passoX = 0;
    var caixa = lateral && lateral.getBoundingClientRect();
    if (caixa && atual.y > caixa.top && atual.y < caixa.bottom && atual.x > caixa.left - BORDA && atual.x < caixa.right + BORDA) {
      if (atual.x < caixa.left + BORDA) passoX = -Math.ceil((caixa.left + BORDA - atual.x) / 4);
      else if (atual.x > caixa.right - BORDA) passoX = Math.ceil((atual.x - (caixa.right - BORDA)) / 4);
      if (passoX) lateral.scrollLeft += passoX;
    }
    if (passo || passoX) marcarAlvo(areaSob(atual.x, atual.y));
    atual.quadro = requestAnimationFrame(rolarNaBorda);
  }

  document.addEventListener("pointerdown", function (evento) {
    if (atual || evento.button !== 0 || evento.pointerType === "touch") return;
    var cartao = evento.target.closest("[data-arrastavel]");
    var container = cartao && cartao.closest("[data-arrastar]");
    if (!container || evento.target.closest(INTERATIVOS)) return;
    var form = container.querySelector("form[data-arrastar-form]");
    if (!form) return;
    atual = { cartao: cartao, container: container, form: form, x0: evento.clientX, y0: evento.clientY, x: evento.clientX, y: evento.clientY, arrastando: false };
  });

  document.addEventListener("pointermove", function (evento) {
    if (!atual) return;
    atual.x = evento.clientX;
    atual.y = evento.clientY;
    if (!atual.arrastando) {
      if (Math.hypot(atual.x - atual.x0, atual.y - atual.y0) < LIMIAR) return;
      iniciar();
      atual.quadro = requestAnimationFrame(rolarNaBorda);
    }
    evento.preventDefault();
    moverFantasma(atual.x, atual.y);
    marcarAlvo(areaSob(atual.x, atual.y));
  });

  document.addEventListener("pointerup", function () {
    var fim = terminar();
    if (!fim || !fim.arrastando || !fim.alvo) return;
    var ids = quemMuda(fim.cartoes, fim.alvo).map(function (c) { return c.dataset.id; });
    if (ids.length) enviar(fim.form, ids, fim.alvo.dataset.destino);
  });

  document.addEventListener("pointercancel", function () { terminar(); });
  window.addEventListener("blur", function () { terminar(); });

  document.addEventListener("keydown", function (evento) {
    if (evento.key !== "Escape" || !atual || !atual.arrastando) return;
    evento.preventDefault();
    evento.stopImmediatePropagation(); // o Esc cancela o arrasto, não limpa a seleção do lote
    terminar();
  }, true);

  document.addEventListener("click", function (evento) {
    if (performance.now() - fimDoArrasto > 400) return;
    evento.stopPropagation();
    evento.preventDefault();
  }, true);

  // Imagens e links dentro do cartão não abrem o arrastar nativo do navegador.
  document.addEventListener("dragstart", function (evento) {
    if (evento.target.closest && evento.target.closest("[data-arrastar] [data-arrastavel]")) evento.preventDefault();
  });
})();

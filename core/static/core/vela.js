// Login: as duas chamas da Madalena penitente (La Tour) tremulam. O shader desloca só os pixels
// das chamas; no resto da pintura só a luz da vela oscila de leve. Sem WebGL, com "reduzir
// movimento" ou se o WebGL cair, fica a pintura estática do CSS (.pagina-login::before).
(function () {
  var tela = document.querySelector("canvas.vela");
  var calmo = matchMedia("(prefers-reduced-motion: reduce)");
  if (!tela || calmo.matches) return;
  var gl = tela.getContext("webgl");
  if (!gl) return;
  var pagina = tela.closest(".pagina-login");
  var quadro = null;

  function apagar() {
    cancelAnimationFrame(quadro);
    pagina.classList.remove("vela-acesa");
  }
  tela.addEventListener("webglcontextlost", apagar);
  calmo.addEventListener("change", function () { if (calmo.matches) apagar(); });

  var VERTICES = "attribute vec2 p; varying vec2 uv;" +
    "void main(){ uv = vec2(p.x + 1.0, 1.0 - p.y) * 0.5; gl_Position = vec4(p, 0.0, 1.0); }";
  // Coordenadas em pixels da imagem (1100 x 1589).
  var FRAGMENTOS = [
    "precision highp float; varying vec2 uv; uniform sampler2D img; uniform float t;",
    "float h(float n){ return fract(sin(n) * 43758.5453); }",
    "float ruido(float x){ float i = floor(x), f = fract(x); f = f*f*(3.0-2.0*f); return mix(h(i), h(i+1.0), f) * 2.0 - 1.0; }",
    // base presa ao pavio, ponta solta; o deslocamento some entre y 432 e 398, antes da moldura
    "vec2 chama(vec2 px, vec2 base, float alt, float larg, float fase, float sentido){",
    "  float s = clamp((base.y - px.y) / alt, 0.0, 1.15);",
    "  vec2 d = vec2((px.x - base.x) / (larg * 2.4), (px.y - (base.y - alt * 0.5)) / (alt * 0.68));",
    "  float m = smoothstep(1.0, 0.35, length(d)) * smoothstep(398.0, 432.0, px.y);",
    "  float onda = ruido(t*2.3 + fase) * 0.65 + ruido(t*6.1 - s*3.2 + fase) * 0.45;",
    "  float estica = 1.0 + (ruido(t*3.4 + fase + 7.0) * 0.11 + ruido(t*9.0) * 0.035) * m;",
    "  return vec2(-onda * pow(s, 1.6) * 13.0 * m * sentido, (base.y - px.y) * (1.0 - 1.0/estica) * step(px.y, base.y));",
    "}",
    "void main(){",
    "  vec2 tam = vec2(1100.0, 1589.0), px = uv * tam;",
    "  vec2 desvio = chama(px, vec2(820.0, 547.0), 152.0, 17.0, 0.0, 1.0) + chama(px, vec2(765.0, 572.0), 150.0, 17.0, 0.4, -1.0);",
    "  vec3 cor = texture2D(img, (px + desvio) / tam).rgb;",
    // a luz do quarto respira junto, mais forte perto da vela
    "  float luz = ruido(t*2.1) * 0.6 + ruido(t*5.7) * 0.4;",
    "  float perto = exp(-pow(length((px - vec2(800.0, 500.0)) / 430.0), 2.0));",
    "  cor *= 1.0 + luz * 0.13 * perto * vec3(1.15, 1.0, 0.7);",
    "  float halo = exp(-pow(length((px - vec2(820.0, 490.0)) / vec2(55.0, 95.0)), 2.0)) + exp(-pow(length((px - vec2(765.0, 515.0)) / vec2(50.0, 90.0)), 2.0));",
    "  cor += vec3(1.0, 0.62, 0.22) * halo * (0.05 + 0.05 * luz);",
    "  gl_FragColor = vec4(cor, 1.0);",
    "}"
  ].join("\n");

  function shader(tipo, fonte) {
    var s = gl.createShader(tipo);
    gl.shaderSource(s, fonte);
    gl.compileShader(s);
    return s;
  }

  var img = new Image();
  img.onload = function () {
    var prog = gl.createProgram();
    gl.attachShader(prog, shader(gl.VERTEX_SHADER, VERTICES));
    gl.attachShader(prog, shader(gl.FRAGMENT_SHADER, FRAGMENTOS));
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return;
    gl.useProgram(prog);

    // um triângulo que cobre a tela inteira
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    var p = gl.getAttribLocation(prog, "p");
    gl.enableVertexAttribArray(p);
    gl.vertexAttribPointer(p, 2, gl.FLOAT, false, 0, 0);

    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, img);

    var uT = gl.getUniformLocation(prog, "t");
    function pintar(agora) {
      gl.uniform1f(uT, agora / 1000);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      quadro = requestAnimationFrame(pintar);
    }
    pintar(0);
    // só troca a pintura estática pela viva depois do primeiro quadro desenhado
    pagina.classList.add("vela-acesa");
  };
  img.src = tela.dataset.pintura;
})();

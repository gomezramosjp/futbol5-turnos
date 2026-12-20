document.querySelectorAll('input[type="date"]').forEach(function (input) {
  input.addEventListener("click", function () {
    if (input.showPicker) {
      input.showPicker();
    }
  });
});
document.querySelectorAll("form.con-pelota").forEach(function (form) {
  form.addEventListener("submit", async function (evento) {
    evento.preventDefault();
    var boton = form.querySelector("button[type=submit]");
    boton.disabled = true;
    boton.textContent = "⚽";
    boton.classList.add("pelota-girando");

    var esperaMinima = new Promise(function (listo) { setTimeout(listo, 900); });
    var respuesta = await fetch(form.action, { method: "POST", body: new FormData(form) });
    await esperaMinima;

    if (respuesta.redirected && respuesta.url.includes("/confirmado/")) {
      boton.textContent = "";
      boton.classList.replace("pelota-girando", "tilde-ok");
      setTimeout(function () { window.location.replace(respuesta.url); }, 1300);
    } else {
      var html = await respuesta.text();
      document.open();
      document.write(html);
      document.close();
    }
  });
});

var botonMenu = document.querySelector(".boton-menu");
if (botonMenu) {
  botonMenu.addEventListener("click", function () {
    var abierto = botonMenu.closest("nav").classList.toggle("abierto");
    botonMenu.setAttribute("aria-expanded", abierto);
  });
}
document.querySelectorAll(".pestana").forEach(function (pestana) {
  pestana.addEventListener("click", function () {
    var id = pestana.dataset.cancha;
    document.querySelectorAll(".pestana").forEach(function (p) {
      p.classList.toggle("activa", p === pestana);
    });
    document.querySelectorAll(".lista-cancha").forEach(function (lista) {
      lista.hidden = lista.dataset.cancha !== id;
    });
  });
});
function moverIndicador(fila, animar) {
  var activa = fila.querySelector(".pildora.activa");
  var indicador = fila.querySelector(".indicador");
  if (!activa || !indicador) return;
  indicador.classList.toggle("animado", animar);
  indicador.style.left = activa.offsetLeft + "px";
  indicador.style.top = activa.offsetTop + "px";
  indicador.style.width = activa.offsetWidth + "px";
  indicador.style.height = activa.offsetHeight + "px";
}

var filasPildoras = document.querySelectorAll(".pildoras");
var ultimoPedido = 0;

filasPildoras.forEach(function (fila) {
  moverIndicador(fila, false);

  fila.addEventListener("click", async function (evento) {
    var link = evento.target.closest(".pildora");
    if (!link || link.classList.contains("activa")) return;
    evento.preventDefault();

    // 1) Marcar la nueva y deslizar el indicador
    fila.querySelector(".pildora.activa").classList.remove("activa");
    link.classList.add("activa");
    moverIndicador(fila, true);

    // 2) Las píldoras de la OTRA fila pasan a llevar el dato nuevo
    var param = fila.dataset.param;
    var valor = new URL(link.href).searchParams.get(param);
    filasPildoras.forEach(function (otra) {
      if (otra === fila) return;
      otra.querySelectorAll(".pildora").forEach(function (a) {
        var url = new URL(a.href);
        url.searchParams.set(param, valor);
        a.href = url;
      });
    });

    // 3) La barra de direcciones muestra la elección (sin recargar)
    history.replaceState(null, "", link.href);

    // 4) Pedir la página nueva y cambiar solo los horarios
    var zona = document.querySelector("#zona-horarios");
    var pedido = ++ultimoPedido;
    var aviso = setTimeout(function () { zona.classList.add("cargando"); }, 200);
    try {
      var respuesta = await fetch(link.href);
      var html = await respuesta.text();
      if (pedido !== ultimoPedido) return;  // ya tocó otra píldora
      var nuevo = new DOMParser().parseFromString(html, "text/html");
      zona.replaceWith(nuevo.querySelector("#zona-horarios"));
    } catch (error) {
      window.location.href = link.href;     // si falla, recarga normal
    } finally {
      clearTimeout(aviso);
    }
  });
});

window.addEventListener("resize", function () {
  filasPildoras.forEach(function (fila) { moverIndicador(fila, false); });
});
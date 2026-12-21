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

document.querySelectorAll(".cuenta-regresiva").forEach(function (caja) {
  var vence = new Date(caja.dataset.vence);
  var reloj;
  function actualizar() {
    var resto = Math.floor((vence - new Date()) / 1000);
    if (resto <= 0) {
      clearInterval(reloj);
      caja.textContent = "Se venció el plazo";
      if (resto > -5) setTimeout(function () { location.reload(); }, 2000);
      return;
    }
    var min = Math.floor(resto / 60);
    var seg = String(resto % 60).padStart(2, "0");
    caja.textContent = "⏱ " + min + ":" + seg;
  }
  reloj = setInterval(actualizar, 1000);
  actualizar();
});
var ticketPendiente = document.querySelector('.ticket[data-estado="PENDIENTE_SENA"]');
if (ticketPendiente) {
  setInterval(async function () {
    var respuesta = await fetch(ticketPendiente.dataset.urlEstado);
    var datos = await respuesta.json();
    if (datos.estado !== ticketPendiente.dataset.estado) {
      // ?ok=1 para que muestre la animación del tilde
      location.replace(location.pathname + (datos.estado === "CANCELADO" ? "" : "?ok=1"));
    }
  }, 15000);
}
document.querySelectorAll("[data-dialogo]").forEach(function (boton) {
  boton.addEventListener("click", function () {
    document.getElementById(boton.dataset.dialogo).showModal();
  });
});
document.querySelectorAll("dialog").forEach(function (ventana) {
  ventana.addEventListener("click", function (evento) {
    if (evento.target === ventana) ventana.close();   // click afuera = cerrar
  });
});
document.querySelectorAll("[data-cerrar]").forEach(function (boton) {
  boton.addEventListener("click", function () { boton.closest("dialog").close(); });
});
var aAbrir = document.querySelector("[data-abrir]");
if (aAbrir) {
  var ventana = document.getElementById(aAbrir.dataset.abrir);
  if (ventana) ventana.showModal();
}

var dialogoNuevo = document.getElementById("nuevo-turno");
if (dialogoNuevo) {
  var formNuevo = dialogoNuevo.querySelector("form");
  document.querySelectorAll("[data-nuevo]").forEach(function (celda) {
    celda.addEventListener("click", function () {
      formNuevo.reset();                              // limpia lo del turno anterior
      formNuevo.cancha_id.value = celda.dataset.cancha;
      formNuevo.hora.value = celda.dataset.hora;
      document.getElementById("nuevo-titulo").textContent =
        celda.dataset.canchaNombre + " · " + celda.dataset.hora + " hs";
      dialogoNuevo.showModal();
      formNuevo.nombre.focus();
    });
  });
}
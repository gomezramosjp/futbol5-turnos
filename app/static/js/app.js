// OJO: en la agenda, parte de la página se reemplaza con fetch.
// Por eso los clics se escuchan en "document" (delegación):
// así funcionan también con los botones nuevos que llegan.
 
document.addEventListener("click", function (evento) {
  var input = evento.target.closest('input[type="date"]');
  if (input && input.showPicker) input.showPicker();
});
// Al enviar: el botón muestra la ruedita de Pico y no se puede volver a tocar
document.querySelectorAll("form.con-envio").forEach(function (form) {
  form.addEventListener("submit", function () {
    var boton = form.querySelector("button[type=submit], button:not([type])");
    boton.setAttribute("aria-busy", "true");
    boton.disabled = true;
  });
});
// Si volvés con "atrás", el botón vuelve a la normalidad
window.addEventListener("pageshow", function (evento) {
  if (!evento.persisted) return;
  document.querySelectorAll("form.con-envio button[aria-busy]").forEach(function (boton) {
    boton.removeAttribute("aria-busy");
    boton.disabled = false;
  });
});
 
var botonMenu = document.querySelector(".boton-menu");
if (botonMenu) {
  botonMenu.addEventListener("click", function () {
    var abierto = botonMenu.closest("nav").classList.toggle("abierto");
    botonMenu.setAttribute("aria-expanded", abierto);
  });
}
document.addEventListener("click", function (evento) {
  var pestana = evento.target.closest(".pestana");
  if (!pestana) return;
  var id = pestana.dataset.cancha;
  document.querySelectorAll(".pestana").forEach(function (p) {
    p.classList.toggle("activa", p === pestana);
  });
  document.querySelectorAll(".lista-cancha").forEach(function (lista) {
    lista.hidden = lista.dataset.cancha !== id;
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
 
    // 4) Pedir la página nueva y cambiar solo la zona
    //    (en la reserva: #zona-horarios; en la agenda: la que diga data-zona)
    var selector = fila.dataset.zona || "#zona-horarios";
    var zona = document.querySelector(selector);
    var pedido = ++ultimoPedido;
    var aviso = setTimeout(function () { zona.classList.add("cargando"); }, 200);
    try {
      var respuesta = await fetch(link.href);
      var html = await respuesta.text();
      if (pedido !== ultimoPedido) return;  // ya tocó otra píldora
      var nuevo = new DOMParser().parseFromString(html, "text/html");
      zona.replaceWith(nuevo.querySelector(selector));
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
document.addEventListener("click", function (evento) {
  var boton = evento.target.closest("[data-dialogo]");
  if (boton) document.getElementById(boton.dataset.dialogo).showModal();
 
  var cerrar = evento.target.closest("[data-cerrar]");
  if (cerrar) cerrar.closest("dialog").close();
 
  // click afuera = cerrar (el clic "cae" en el <dialog> mismo)
  if (evento.target.tagName === "DIALOG") evento.target.close();
});
var aAbrir = document.querySelector("[data-abrir]");
if (aAbrir) {
  var ventana = document.getElementById(aAbrir.dataset.abrir);
  if (ventana) ventana.showModal();
}
 
document.addEventListener("click", function (evento) {
  var celda = evento.target.closest("[data-nuevo]");
  if (!celda) return;
  // Lo buscamos acá adentro: si la zona se reemplazó, es un diálogo nuevo
  var dialogoNuevo = document.getElementById("nuevo-turno");
  var formNuevo = dialogoNuevo.querySelector("form");
  formNuevo.reset();                              // limpia lo del turno anterior
  formNuevo.cancha_id.value = celda.dataset.cancha;
  formNuevo.hora.value = celda.dataset.hora;
  document.getElementById("nuevo-titulo").textContent =
    celda.dataset.canchaNombre + " · " + celda.dataset.hora + " hs";
  dialogoNuevo.showModal();
  formNuevo.nombre.focus();
});
// Si volvés con "atrás", el navegador muestra una copia vieja: la recargamos
window.addEventListener("pageshow", function (evento) {
  if (evento.persisted && document.querySelector(".ticket")) location.reload();
});
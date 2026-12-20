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
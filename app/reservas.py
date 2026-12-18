import secrets

from datetime import date, time

from flask import Blueprint, flash, render_template, request, redirect, url_for

from app import db
from app.disponibilidad import horas_disponibles
from app.models import Cancha, Turno
from app.tiempo import ahora_local
from sqlalchemy.exc import IntegrityError

bp = Blueprint("reservas", __name__, url_prefix="/reservar")

ALFABETO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generar_codigo():
    """Código de 8 caracteres, sin O/0 ni I/1 para que no se confundan."""
    return "".join(secrets.choice(ALFABETO) for _ in range(8))


@bp.route("/")
def elegir():
    canchas = db.session.scalars(
        db.select(Cancha).where(Cancha.activa).order_by(Cancha.nombre)
    ).all()
    hoy = ahora_local().date()

    fecha_txt = request.args.get("fecha", "")
    cancha_id = request.args.get("cancha_id", type=int)
    horas = None  # None = todavía no buscó

    if fecha_txt and cancha_id:
        try:
            fecha = date.fromisoformat(fecha_txt)
        except ValueError:
            fecha = None
        cancha = db.session.get(Cancha, cancha_id)
        if fecha is None or fecha < hoy:
            flash("Elegí una fecha válida, de hoy en adelante.")
        elif cancha is None or not cancha.activa:
            flash("Esa cancha no está disponible.")
        else:
            horas = horas_disponibles(cancha_id, fecha)

    return render_template(
        "reservas/elegir.html",
        canchas=canchas, hoy=hoy, fecha=fecha_txt,
        cancha_id=cancha_id, horas=horas,
    )

def leer_pedido(datos):
    """Valida cancha, fecha y hora. Devuelve (cancha, fecha, hora) o None."""
    try:
        fecha = date.fromisoformat(datos.get("fecha", ""))
        hora = time.fromisoformat(datos.get("hora", ""))
    except ValueError:
        return None
    cancha_id = datos.get("cancha_id", type=int)
    cancha = db.session.get(Cancha, cancha_id) if cancha_id else None
    if cancha is None or not cancha.activa:
        return None
    if hora not in horas_disponibles(cancha.id, fecha):
        return None
    return cancha, fecha, hora

@bp.route("/nuevo", methods=["GET", "POST"])
def nuevo():
    pedido = leer_pedido(request.args)
    if pedido is None:
        flash("Ese turno no está disponible. Elegí otro.")
        return redirect(url_for("reservas.elegir"))
    cancha, fecha, hora = pedido

    if request.method == "POST":
        nombre = request.form["nombre"].strip()
        telefono = request.form["telefono"].strip()
        if not nombre or not telefono:
            flash("Nombre y teléfono son obligatorios.")
        else:
            turno = Turno(
                cancha_id=cancha.id, fecha=fecha, hora_inicio=hora,
                nombre_cliente=nombre, telefono_cliente=telefono,
                codigo_reserva=generar_codigo(),
                precio=cancha.precio_hora, monto_sena=cancha.monto_sena,
            )
            db.session.add(turno)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("Alguien reservó ese turno recién. Elegí otro.")
                return redirect(url_for("reservas.elegir"))
            return redirect(url_for("reservas.confirmado", codigo=turno.codigo_reserva))

    return render_template("reservas/nuevo.html", cancha=cancha, fecha=fecha, hora=hora)


@bp.route("/confirmado/<codigo>")
def confirmado(codigo):
    turno = db.first_or_404(db.select(Turno).where(Turno.codigo_reserva == codigo))
    cancha = db.session.get(Cancha, turno.cancha_id)
    return render_template("reservas/confirmado.html", turno=turno, cancha=cancha)
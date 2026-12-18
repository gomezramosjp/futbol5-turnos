from datetime import date

from flask import Blueprint, flash, render_template, request

from app import db
from app.disponibilidad import horas_disponibles
from app.models import Cancha
from app.tiempo import ahora_local

bp = Blueprint("reservas", __name__, url_prefix="/reservar")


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
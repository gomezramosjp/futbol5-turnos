from datetime import date, time, timedelta

from flask import Blueprint, render_template, request, flash, redirect, url_for
from flask_login import login_required

from app import db
from app.disponibilidad import cancelar_vencidos
from app.models import Cancha, EstadoTurno, HorarioAtencion, Turno
from app.tiempo import ahora_local

bp = Blueprint("agenda", __name__, url_prefix="/admin/agenda")


@bp.route("/")
@login_required
def ver():
    cancelar_vencidos()
    try:
        fecha = date.fromisoformat(request.args.get("fecha", ""))
    except ValueError:
        fecha = ahora_local().date()

    canchas = db.session.scalars(
        db.select(Cancha).where(Cancha.activa).order_by(Cancha.nombre)
    ).all()
    horario = db.session.scalar(
        db.select(HorarioAtencion).where(HorarioAtencion.dia_semana == fecha.weekday())
    )
    horas = []
    if horario:
        horas = [time(h) for h in range(horario.hora_apertura, horario.hora_cierre)]

    turnos = db.session.scalars(
        db.select(Turno).where(Turno.fecha == fecha, Turno.estado != EstadoTurno.CANCELADO)
    )
    ocupados = {(t.cancha_id, t.hora_inicio): t for t in turnos}

    

    return render_template("agenda/dia.html", fecha=fecha, canchas=canchas, anterior=fecha - timedelta(days=1),
         siguiente=fecha + timedelta(days=1),horas=horas, ocupados=ocupados, transiciones=TRANSICIONES)

TRANSICIONES = {
    EstadoTurno.PENDIENTE_SENA: [EstadoTurno.SENADO, EstadoTurno.PAGADO, EstadoTurno.CANCELADO],
    EstadoTurno.SENADO: [EstadoTurno.PAGADO, EstadoTurno.CANCELADO],
    EstadoTurno.PAGADO: [EstadoTurno.CANCELADO],
    EstadoTurno.CANCELADO: [],
}


@bp.route("/turno/<int:turno_id>/estado", methods=["POST"])
@login_required
def cambiar_estado(turno_id):
    turno = db.get_or_404(Turno, turno_id)
    try:
        nuevo = EstadoTurno[request.form.get("estado", "")]
    except KeyError:
        nuevo = None
    if nuevo not in TRANSICIONES[turno.estado]:
        flash("No se puede hacer ese cambio.")
    else:
        if nuevo == EstadoTurno.PAGADO:
            turno.registrar_pago(turno.resta)
        elif nuevo == EstadoTurno.SENADO:
            turno.registrar_pago(turno.monto_sena - turno.monto_pagado)
        else:
            turno.estado = nuevo
            if nuevo == EstadoTurno.CANCELADO:
                turno.cancelado_en = ahora_local()
        db.session.commit()
    return redirect(url_for("agenda.ver", fecha=turno.fecha.isoformat()))


@bp.route("/turno/<int:turno_id>/pago", methods=["POST"])
@login_required
def registrar_pago(turno_id):
    turno = db.get_or_404(Turno, turno_id)
    monto = request.form.get("monto", type=int)  # None si no es número
    if turno.estado == EstadoTurno.CANCELADO or monto is None or not 0 < monto <= turno.resta:
        flash("Monto inválido.")
    else:
        turno.registrar_pago(monto)
        db.session.commit()
    return redirect(url_for("agenda.ver", fecha=turno.fecha.isoformat()))
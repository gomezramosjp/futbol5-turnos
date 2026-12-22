from datetime import date, time, timedelta
 
from flask import Blueprint, render_template, request, flash, redirect, url_for
from flask_login import login_required
 
from app import db
from app.disponibilidad import cancelar_vencidos, generar_fijos
from app.models import Cancha, EstadoTurno, HorarioAtencion, TipoCancha, Turno
from app.tiempo import ahora_local
from sqlalchemy.exc import IntegrityError
from app.codigos import generar_codigo
from app.validaciones import limpiar_nombre, limpiar_telefono, orden_natural
 
bp = Blueprint("agenda", __name__, url_prefix="/admin/agenda")
 
 
def volver_a_agenda(fecha, cancha_id, **extra):
    """Vuelve a la agenda de ese día, mostrando el tipo de esa cancha."""
    cancha = db.session.get(Cancha, cancha_id)
    return redirect(url_for("agenda.ver", fecha=fecha.isoformat(), tipo_id=cancha.tipo_id, **extra))
 
 
@bp.route("/")
@login_required
def ver():
    cancelar_vencidos()
    generar_fijos()
    try:
        fecha = date.fromisoformat(request.args.get("fecha", ""))
    except ValueError:
        fecha = ahora_local().date()
 
    # Canchas a mostrar: las activas y las de baja que tengan turnos ese día
    con_turnos = db.select(Turno.cancha_id).where(
        Turno.fecha == fecha, Turno.estado != EstadoTurno.CANCELADO)
    visible = db.or_(Cancha.activa, Cancha.id.in_(con_turnos))

    tipos = db.session.scalars(
        db.select(TipoCancha)
        .where(TipoCancha.id.in_(db.select(Cancha.tipo_id).where(visible)))
        .order_by(TipoCancha.nombre)
    ).all()
    # Tipo: el que pidió, si existe; si no, el primero
    tipo_id = request.args.get("tipo_id", type=int)
    tipo = next((t for t in tipos if t.id == tipo_id), tipos[0] if tipos else None)
 
    canchas = []
    if tipo:
        canchas = db.session.scalars(
            db.select(Cancha).where(visible, Cancha.tipo_id == tipo.id)
        ).all()
        canchas = sorted(canchas, key=lambda c: orden_natural(c.nombre))
    horario = db.session.scalar(
        db.select(HorarioAtencion).where(HorarioAtencion.dia_semana == fecha.weekday())
    )
    horas = []
    if horario:
        horas = [time(h) for h in range(horario.hora_apertura, horario.hora_cierre)]
 
    # Solo los turnos de las canchas que mostramos
    turnos = db.session.scalars(
        db.select(Turno).where(
            Turno.fecha == fecha,
            Turno.estado != EstadoTurno.CANCELADO,
            Turno.cancha_id.in_([c.id for c in canchas]),
        )
    )
    ocupados = {(t.cancha_id, t.hora_inicio): t for t in turnos}
 
    return render_template(
        "agenda/dia.html", fecha=fecha, canchas=canchas, tipos=tipos, tipo=tipo,
        anterior=fecha - timedelta(days=1), siguiente=fecha + timedelta(days=1),
        horas=horas, ocupados=ocupados, transiciones=TRANSICIONES,
    )
 
 
TRANSICIONES = {
    EstadoTurno.SENADO: [EstadoTurno.PAGADO, EstadoTurno.CANCELADO],
    EstadoTurno.PAGADO: [EstadoTurno.CANCELADO],
    EstadoTurno.CANCELADO: [],
    EstadoTurno.PENDIENTE_SENA: [EstadoTurno.CONFIRMADO, EstadoTurno.SENADO, EstadoTurno.PAGADO, EstadoTurno.CANCELADO],
    EstadoTurno.CONFIRMADO: [EstadoTurno.SENADO, EstadoTurno.PAGADO, EstadoTurno.CANCELADO],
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
                turno.motivo_cancelacion = "admin"
        db.session.commit()
    return volver_a_agenda(turno.fecha, turno.cancha_id)
 
 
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
    return volver_a_agenda(turno.fecha, turno.cancha_id)
 
@bp.route("/buscar")
@login_required
def buscar():
    q = request.args.get("q", "").strip()
    if not q:
        return redirect(url_for("agenda.ver"))
 
    # ¿Es un código de reserva? Vamos directo al turno.
    turno = db.session.scalar(db.select(Turno).where(Turno.codigo_reserva == q.upper()))
    if turno:
        return volver_a_agenda(turno.fecha, turno.cancha_id, abrir=turno.id)
 
    # Si no, buscamos por nombre o teléfono (de hoy en adelante)
    filtro = Turno.nombre_cliente.ilike(f"%{q}%")
    digitos = "".join(c for c in q if c.isdigit())
    if digitos:
        filtro = db.or_(filtro, Turno.telefono_cliente.contains(digitos))
    turnos = db.session.scalars(
        db.select(Turno)
        .where(filtro, Turno.fecha >= ahora_local().date(), Turno.estado != EstadoTurno.CANCELADO)
        .order_by(Turno.fecha, Turno.hora_inicio)
        .limit(20)
    ).all()
    if len(turnos) == 1:   # uno solo: lo abrimos directo
        t = turnos[0]
        return volver_a_agenda(t.fecha, t.cancha_id, abrir=t.id)
    canchas = {c.id: c.nombre for c in db.session.scalars(db.select(Cancha))}
    return render_template("agenda/buscar.html", q=q, turnos=turnos, canchas=canchas)
 
@bp.route("/nuevo", methods=["POST"])
@login_required
def nuevo_turno():
    """El admin carga un turno a mano: nace Confirmado (no vence)."""
    cancha = db.session.get(Cancha, request.form.get("cancha_id", type=int) or 0)
    try:
        fecha = date.fromisoformat(request.form.get("fecha", ""))
        hora = time.fromisoformat(request.form.get("hora", ""))
    except ValueError:
        cancha = None
    if cancha is None:
        flash("Turno inválido.")
        return redirect(url_for("agenda.ver"))
    volver = volver_a_agenda(fecha, cancha.id)
 
    nombre = limpiar_nombre(request.form.get("nombre", ""))
    tel_texto = request.form.get("telefono", "").strip()
    telefono = limpiar_telefono(tel_texto) if tel_texto else ""   # opcional
    monto = request.form.get("monto", type=int) or 0
    precio = cancha.tipo.precio_para(hora)
 
    if nombre is None:
        flash("Escribí el nombre con letras (2 a 40).")
        return volver
    if telefono is None:
        flash("Teléfono inválido (10 dígitos, ej 2644123456) o dejalo vacío.")
        return volver
    if not 0 <= monto <= precio:
        flash("El monto cobrado no puede superar el precio.")
        return volver
 
    turno = Turno(
        cancha_id=cancha.id, fecha=fecha, hora_inicio=hora,
        nombre_cliente=nombre, telefono_cliente=telefono,
        codigo_reserva=generar_codigo(),
        precio=precio, monto_sena=cancha.tipo.monto_sena,
        monto_pagado=0,                      # explícito: registrar_pago le suma
        estado=EstadoTurno.CONFIRMADO,
    )
    if monto:
        turno.registrar_pago(monto)          # pasa solo a Señado o Pagado
    db.session.add(turno)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("Ese horario se ocupó recién. Elegí otro.")
    return volver
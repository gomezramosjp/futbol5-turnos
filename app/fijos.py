from datetime import date, time, timedelta

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required

from app import db
from app.disponibilidad import DIAS_FIJOS, generar_fijos
from app.horarios import DIAS
from app.models import Cancha, EstadoTurno, HorarioAtencion, TipoCancha, Turno, TurnoFijo
from app.tiempo import ahora_local, turno_empezado
from app.validaciones import limpiar_nombre, limpiar_telefono

bp = Blueprint("fijos", __name__, url_prefix="/admin/fijos")


@bp.route("/")
@login_required
def listar():
    fijos = db.session.scalars(
        db.select(TurnoFijo).where(TurnoFijo.activo)
        .order_by(TurnoFijo.dia_semana, TurnoFijo.hora_inicio)
    ).all()
    return render_template("fijos/listado.html", fijos=fijos, dias=DIAS)


def leer_fijo(form):
    """Arma un TurnoFijo con lo que mandó el form, o None (y deja el flash)."""
    tipo = db.session.get(TipoCancha, form.get("tipo_id", type=int) or 0)
    dia = form.get("dia_semana", type=int)
    hora = form.get("hora", type=int)
    nombre = limpiar_nombre(form.get("nombre", ""))
    tel_texto = form.get("telefono", "").strip()
    telefono = limpiar_telefono(tel_texto) if tel_texto else ""   # opcional
    try:
        desde = date.fromisoformat(form.get("desde", ""))
        hasta = date.fromisoformat(form["hasta"]) if form.get("hasta") else None
    except ValueError:
        desde = None

    if tipo is None or dia not in range(7) or hora is None or desde is None:
        flash("Revisá tipo de cancha, día, hora y fechas.")
        return None
    horario = db.session.scalar(
        db.select(HorarioAtencion).where(HorarioAtencion.dia_semana == dia)
    )
    if horario is None or not horario.hora_apertura <= hora < horario.hora_cierre:
        flash(f"El {DIAS[dia]} a las {hora} el complejo está cerrado.")
        return None
    if hasta and hasta < desde:
        flash("La fecha de fin no puede ser antes del inicio.")
        return None
    if nombre is None:
        flash("Escribí el nombre con letras (2 a 40).")
        return None
    if telefono is None:
        flash("Teléfono inválido (10 dígitos, ej 2644123456) o dejalo vacío.")
        return None
    return TurnoFijo(tipo_id=tipo.id, dia_semana=dia, hora_inicio=time(hora),
                     nombre_cliente=nombre, telefono_cliente=telefono,
                     desde=desde, hasta=hasta)


def fechas_salteadas(fijo):
    """Fechas próximas en que le tocaba jugar pero el lugar ya estaba ocupado."""
    ahora = ahora_local()
    tiene_turno = set(db.session.scalars(
        db.select(Turno.fecha).where(Turno.turno_fijo_id == fijo.id)
    ))
    salteadas = []
    for dias in range(DIAS_FIJOS):
        fecha = ahora.date() + timedelta(days=dias)
        if (fijo.toca_el(fecha) and fecha not in tiene_turno
                and not turno_empezado(fecha, fijo.hora_inicio, ahora)):
            salteadas.append(fecha)
    return salteadas


@bp.route("/nuevo", methods=["GET", "POST"])
@login_required
def nuevo():
    if request.method == "POST":
        fijo = leer_fijo(request.form)
        if fijo:
            db.session.add(fijo)
            db.session.commit()
            generar_fijos()
            for fecha in fechas_salteadas(fijo):
                flash(f"Ojo: el {fecha:%d/%m} no quedaba ninguna cancha libre, esa semana no se reservó.")
            flash(f"Fijo de {fijo.nombre_cliente} guardado.")
            return redirect(url_for("fijos.listar"))
    tipos = db.session.scalars(
        db.select(TipoCancha)
        .where(TipoCancha.id.in_(db.select(Cancha.tipo_id).where(Cancha.activa)))
        .order_by(TipoCancha.nombre)
    ).all()
    return render_template("fijos/form.html", tipos=tipos, dias=DIAS,
                           hoy=ahora_local().date())


@bp.route("/<int:fijo_id>/baja", methods=["POST"])
@login_required
def baja(fijo_id):
    """Lo da de baja y libera los turnos que todavía no se pagaron."""
    fijo = db.get_or_404(TurnoFijo, fijo_id)
    ahora = ahora_local()
    fijo.activo = False
    fijo.hasta = ahora.date()
    futuros = db.session.scalars(db.select(Turno).where(
        Turno.turno_fijo_id == fijo.id,
        Turno.fecha >= ahora.date(),
        Turno.estado == EstadoTurno.CONFIRMADO,
    ))
    for turno in futuros:
        if not turno_empezado(turno.fecha, turno.hora_inicio, ahora):
            turno.estado = EstadoTurno.CANCELADO
            turno.cancelado_en = ahora
            turno.motivo_cancelacion = "admin"
    db.session.commit()
    flash(f"Fijo de {fijo.nombre_cliente} dado de baja. "
          "Si alguna semana ya estaba señada o pagada, cancelala desde la agenda.")
    return redirect(url_for("fijos.listar"))

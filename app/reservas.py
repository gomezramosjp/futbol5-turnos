import secrets

from datetime import date, time

from flask import Blueprint, flash, render_template, request, redirect, url_for

from app import db, limiter
from app.disponibilidad import horas_disponibles,  libres_por_tipo
from app.models import Cancha, Turno, EstadoTurno, TipoCancha
from app.tiempo import ahora_local, turno_empezado
from sqlalchemy.exc import IntegrityError

bp = Blueprint("reservas", __name__, url_prefix="/reservar")

ALFABETO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CANCELABLES = (EstadoTurno.PENDIENTE_SENA,)
MAX_PENDIENTES = 2


@bp.route("/cancelar", methods=["GET", "POST"])
def cancelar():
    codigo = request.args.get("codigo", "").strip().upper()
    turno = cancha = None
    if codigo:
        turno = db.session.scalar(
            db.select(Turno).where(Turno.codigo_reserva == codigo)
        )
        if turno is None:
            flash("No encontramos ninguna reserva con ese código.")
        else:
            cancha = db.session.get(Cancha, turno.cancha_id)

    cancelable = (turno is not None
                  and turno.estado in CANCELABLES
                  and not turno_empezado(turno.fecha, turno.hora_inicio))

    if request.method == "POST":
        if cancelable:
            turno.estado = EstadoTurno.CANCELADO
            turno.cancelado_en = ahora_local()
            db.session.commit()
            flash("Listo, tu reserva quedó cancelada.")
        else:
            flash("Tu turno ya está señado o pagado: para cancelarlo comunicate con el complejo.")
        return redirect(url_for("reservas.cancelar", codigo=codigo))

    return render_template("reservas/cancelar.html", codigo=codigo,
                           turno=turno, cancha=cancha, cancelable=cancelable)


def generar_codigo():
    """Código de 8 caracteres, sin O/0 ni I/1 para que no se confundan."""
    return "".join(secrets.choice(ALFABETO) for _ in range(8))

def pendientes_de(telefono):
    """Cuántos turnos sin señar tiene ese teléfono."""
    return db.session.scalar(
        db.select(db.func.count()).select_from(Turno).where(
            Turno.telefono_cliente == telefono,
            Turno.estado == EstadoTurno.PENDIENTE_SENA,
        )
    )

@bp.route("/")
def elegir():
    tipos = db.session.scalars(
        db.select(TipoCancha)
        .where(TipoCancha.id.in_(db.select(Cancha.tipo_id).where(Cancha.activa)))
        .order_by(TipoCancha.nombre)
    ).all()
    hoy = ahora_local().date()

    fecha_txt = request.args.get("fecha", "")
    tipo_id = request.args.get("tipo_id", type=int)
    tipo = None
    horas = None  # None = todavía no buscó

    if fecha_txt and tipo_id:
        try:
            fecha = date.fromisoformat(fecha_txt)
        except ValueError:
            fecha = None
        tipo = db.session.get(TipoCancha, tipo_id)
        if fecha is None or fecha < hoy:
            flash("Elegí una fecha válida, de hoy en adelante.")
        elif tipo is None or tipo not in tipos:
            flash("Ese tipo de cancha no está disponible.")
        else:
            horas = list(libres_por_tipo(tipo_id, fecha))

    return render_template(
        "reservas/elegir.html",
        tipos=tipos, hoy=hoy, fecha=fecha_txt,
        tipo_id=tipo_id, tipo=tipo, horas=horas,
    )

def leer_pedido(datos):
    """Valida tipo, fecha y hora. Devuelve (tipo, fecha, hora, canchas_libres) o None."""
    try:
        fecha = date.fromisoformat(datos.get("fecha", ""))
        hora = time.fromisoformat(datos.get("hora", ""))
    except ValueError:
        return None
    tipo_id = datos.get("tipo_id", type=int)
    tipo = db.session.get(TipoCancha, tipo_id) if tipo_id else None
    if tipo is None:
        return None
    canchas_libres = libres_por_tipo(tipo.id, fecha).get(hora)
    if not canchas_libres:
        return None
    return tipo, fecha, hora, canchas_libres


@bp.route("/nuevo", methods=["GET", "POST"])
@limiter.limit("5 per hour", methods=["POST"])
def nuevo():
    pedido = leer_pedido(request.args)
    if pedido is None:
        flash("Ese turno no está disponible. Elegí otro.")
        return redirect(url_for("reservas.elegir"))
    tipo, fecha, hora, canchas_libres = pedido

    if request.method == "POST":
        nombre = request.form["nombre"].strip()
        telefono = "".join(c for c in request.form["telefono"] if c.isdigit())
        if not nombre or not telefono:
            flash("Nombre y teléfono son obligatorios.")
        elif pendientes_de(telefono) >= MAX_PENDIENTES:
            flash("Ya tenés reservas sin señar. Señá o cancelá una antes de pedir otra.")
        else:
            for cancha_id in canchas_libres:
                turno = Turno(
                    cancha_id=cancha_id, fecha=fecha, hora_inicio=hora,
                    nombre_cliente=nombre, telefono_cliente=telefono,
                    codigo_reserva=generar_codigo(),
                    precio=tipo.precio_para(hora), monto_sena=tipo.monto_sena,
                )
                db.session.add(turno)
                try:
                    db.session.commit()
                except IntegrityError:
                    db.session.rollback()  # otro la ganó: probamos la siguiente
                else:
                    return redirect(url_for("reservas.confirmado", codigo=turno.codigo_reserva))
            flash("Alguien reservó ese horario recién. Elegí otro.")
            return redirect(url_for("reservas.elegir"))
    return render_template("reservas/nuevo.html", tipo=tipo, fecha=fecha, hora=hora, precio=tipo.precio_para(hora))


@bp.route("/confirmado/<codigo>")
def confirmado(codigo):
    turno = db.first_or_404(db.select(Turno).where(Turno.codigo_reserva == codigo))
    cancha = db.session.get(Cancha, turno.cancha_id)
    return render_template("reservas/confirmado.html", turno=turno, cancha=cancha)

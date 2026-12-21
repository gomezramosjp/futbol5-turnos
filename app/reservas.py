from datetime import date, time, timedelta

from flask import Blueprint, flash, render_template, request, redirect, url_for, session

from app import db, limiter
from app.disponibilidad import horas_disponibles,  libres_por_tipo, cancelar_vencidos
from app.models import Cancha, Turno, EstadoTurno, TipoCancha
from app.tiempo import ahora_local, turno_empezado
from app.pagos import crear_link_pago, link_vigente
from app.validaciones import limpiar_nombre, limpiar_telefono
from app.pagos import confirmar_pago
from app.codigos import generar_codigo
from sqlalchemy.exc import IntegrityError

bp = Blueprint("reservas", __name__, url_prefix="/reservar")

CANCELABLES = (EstadoTurno.PENDIENTE_SENA,)
MAX_PENDIENTES = 2
DIAS_CORTOS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
DIAS_A_MOSTRAR = 7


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
            turno.motivo_cancelacion = "cliente"
            db.session.commit()
            flash("Listo, tu reserva quedó cancelada.")
        else:
            flash("Tu turno ya está señado o pagado: para cancelarlo comunicate con el complejo.")
        return redirect(url_for("reservas.cancelar", codigo=codigo))

    return render_template("reservas/cancelar.html", codigo=codigo,
                           turno=turno, cancha=cancha, cancelable=cancelable)


def pendientes_de(telefono):
    """Cuántos turnos sin señar tiene ese teléfono."""
    return db.session.scalar(
        db.select(db.func.count()).select_from(Turno).where(
            Turno.telefono_cliente == telefono,
            Turno.estado == EstadoTurno.PENDIENTE_SENA,
        )
    )
def etiqueta_dia(dia, hoy):
    """'Hoy', 'Mañana' o 'Lun 22'."""
    if dia == hoy:
        return "Hoy"
    if dia == hoy + timedelta(days=1):
        return "Mañana"
    return f"{DIAS_CORTOS[dia.weekday()]} {dia.day}"

@bp.route("/")
def elegir():
    tipos = db.session.scalars(
        db.select(TipoCancha)
        .where(TipoCancha.id.in_(db.select(Cancha.tipo_id).where(Cancha.activa)))
        .order_by(TipoCancha.nombre)
    ).all()
    hoy = ahora_local().date()
    dias = [hoy + timedelta(days=i) for i in range(DIAS_A_MOSTRAR)]

    # Tipo: el que pidió, si existe; si no, el primero
    tipo_id = request.args.get("tipo_id", type=int)
    tipo = next((t for t in tipos if t.id == tipo_id), tipos[0] if tipos else None)

    # Fecha: la que pidió, si está dentro de los días que mostramos; si no, hoy
    try:
        fecha = date.fromisoformat(request.args.get("fecha", ""))
    except ValueError:
        fecha = hoy
    if fecha not in dias:
        fecha = hoy

    horas = list(libres_por_tipo(tipo.id, fecha)) if tipo else []

    return render_template(
        "reservas/elegir.html",
        tipos=tipos, tipo=tipo, fecha=fecha, horas=horas,
        dias=[(d, etiqueta_dia(d, hoy)) for d in dias],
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

def leer_datos(form):
    """(nombre, telefono) limpios, o None (y deja el mensaje de error)."""
    nombre = limpiar_nombre(form.get("nombre", ""))
    telefono = limpiar_telefono(form.get("telefono", ""))
    if nombre is None:
        flash("Escribí tu nombre con letras (2 a 40).")
    elif telefono is None:
        flash("Celular inválido: código de área + número, sin 0 ni 15. Ej: 2644123456")
    else:
        return nombre, telefono
    return None


def turno_previo(args):
    """Reserva pendiente que ESTE navegador ya hizo para ese mismo horario."""
    codigo = session.get("ultima_reserva")
    if not codigo:
        return None
    turno = db.session.scalar(db.select(Turno).where(Turno.codigo_reserva == codigo))
    if (turno is None
            or turno.estado == EstadoTurno.CANCELADO
            or turno.fecha.isoformat() != args.get("fecha")
            or turno.hora_inicio.strftime("%H:%M") != args.get("hora")
            or db.session.get(Cancha, turno.cancha_id).tipo_id != args.get("tipo_id", type=int)):
        return None
    return turno

@bp.route("/nuevo", methods=["GET", "POST"])
@limiter.limit("5 per hour", methods=["POST"])
def nuevo():
    previo = turno_previo(request.args)
    if previo:
        datos = leer_datos(request.form) if request.method == "POST" else None
        if datos and previo.estado == EstadoTurno.PENDIENTE_SENA:
            previo.nombre_cliente, previo.telefono_cliente = datos
            db.session.commit()
            flash("Ya tenías este turno apartado: actualizamos tus datos.")
        elif request.method == "GET":
            flash("Ya tenés este turno apartado. Si te equivocaste en algún dato, corregilo acá abajo.")
        return redirect(url_for("reservas.confirmado", codigo=previo.codigo_reserva))
    pedido = leer_pedido(request.args)
    if pedido is None:
        flash("Ese turno no está disponible. Elegí otro.")
        return redirect(url_for("reservas.elegir"))
    tipo, fecha, hora, canchas_libres = pedido

    if request.method == "POST":
        datos = leer_datos(request.form)
        if datos is None:
            pass                                   # el mensaje ya quedó en flash
        elif pendientes_de(datos[1]) >= MAX_PENDIENTES:
            flash("Ya tenés reservas sin señar. Señá o cancelá una antes de pedir otra.")
        else:
            nombre, telefono = datos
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
                    session["ultima_reserva"] = turno.codigo_reserva    
                    return redirect(url_for("reservas.confirmado", codigo=turno.codigo_reserva))
            flash("Alguien reservó ese horario recién. Elegí otro.")
            return redirect(url_for("reservas.elegir"))
    return render_template("reservas/nuevo.html", tipo=tipo, fecha=fecha, hora=hora, precio=tipo.precio_para(hora))


@bp.route("/confirmado/<codigo>")
def confirmado(codigo):
    turno = db.first_or_404(db.select(Turno).where(Turno.codigo_reserva == codigo))
    estado_mp = confirmar_pago(turno)
    recien_senado = estado_mp == "processed" or request.args.get("ok") == "1"
    cancha = db.session.get(Cancha, turno.cancha_id)
    return render_template("reservas/confirmado.html", turno=turno, cancha=cancha, recien_senado=recien_senado, estado_mp=estado_mp)

@bp.route("/corregir/<codigo>", methods=["POST"])
def corregir(codigo):
    turno = db.first_or_404(db.select(Turno).where(Turno.codigo_reserva == codigo))
    if turno.estado == EstadoTurno.PENDIENTE_SENA:
        datos = leer_datos(request.form)
        if datos:
            turno.nombre_cliente, turno.telefono_cliente = datos
            db.session.commit()
            flash("Listo, corregimos tus datos.")
    return redirect(url_for("reservas.confirmado", codigo=codigo))

@bp.route("/estado/<codigo>")
def estado(codigo):
    """La consulta el ticket cada 15 s para saber si cambió el estado."""
    cancelar_vencidos()
    turno = db.first_or_404(db.select(Turno).where(Turno.codigo_reserva == codigo))
    confirmar_pago(turno)
    return {"estado": turno.estado.name}

@bp.route("/pagar/<codigo>")
def pagar(codigo):
    turno = db.first_or_404(db.select(Turno).where(Turno.codigo_reserva == codigo))
    confirmar_pago(turno)          # primero preguntamos a MP si ya pagó
    if turno.estado != EstadoTurno.PENDIENTE_SENA:
        flash("Esta reserva ya no está pendiente de seña.")
        return redirect(url_for("reservas.confirmado", codigo=codigo))
    link = link_vigente(turno)     # si ya hay una orden sin pagar, la reusamos
    if not link:
        cancha = db.session.get(Cancha, turno.cancha_id)
        orden_id, link = crear_link_pago(turno, cancha, turno.monto_sena)
        turno.mp_order_id = orden_id
        db.session.commit()
    return redirect(link)
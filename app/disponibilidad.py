from datetime import time, timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app import db
from app.codigos import generar_codigo
from app.models import EstadoTurno, HorarioAtencion, Turno, TurnoFijo, Cancha
from app.tiempo import ahora_local, turno_empezado, PLAZO_SENA

DIAS_FIJOS = 8  # uno más que los días que ve el cliente


def horas_disponibles(cancha_id, fecha, ahora=None):
    """Horas (time) libres para reservar esa cancha ese día."""
    if ahora is None:
        ahora = ahora_local()
    cancelar_vencidos(ahora)

    horario = db.session.scalar(
        select(HorarioAtencion).where(HorarioAtencion.dia_semana == fecha.weekday())
    )
    if horario is None:
        return []  # ese día el complejo está cerrado

    ocupadas = set(db.session.scalars(
        select(Turno.hora_inicio).where(
            Turno.cancha_id == cancha_id,
            Turno.fecha == fecha,
            Turno.estado != EstadoTurno.CANCELADO,
        )
    ))

    libres = []
    for h in range(horario.hora_apertura, horario.hora_cierre):
        hora = time(h)
        if hora in ocupadas or turno_empezado(fecha, hora, ahora):
            continue
        libres.append(hora)
    return libres

def cancelar_vencidos(ahora=None):
    """Cancela los turnos pendientes de seña que pasaron el plazo."""
    if ahora is None:
        ahora = ahora_local()
    db.session.execute(
        update(Turno)
        .where(
            Turno.estado == EstadoTurno.PENDIENTE_SENA,
            Turno.creado_en < ahora - PLAZO_SENA,
        )
        .values(estado=EstadoTurno.CANCELADO, cancelado_en=ahora,
            motivo_cancelacion="vencido")    
    )
    db.session.commit()

def libres_por_tipo(tipo_id, fecha, ahora=None):
    """{hora: [ids de canchas libres]} para las canchas activas de ese tipo."""
    generar_fijos(ahora)
    canchas = db.session.scalars(
        select(Cancha.id)
        .where(Cancha.tipo_id == tipo_id, Cancha.activa)
        .order_by(Cancha.nombre)
    ).all()
    libres = {}
    for cancha_id in canchas:
        for hora in horas_disponibles(cancha_id, fecha, ahora):
            libres.setdefault(hora, []).append(cancha_id)
    return dict(sorted(libres.items()))


def generar_fijos(ahora=None):
    """Crea los turnos de los fijos para los próximos días."""
    if ahora is None:
        ahora = ahora_local()
    fijos = db.session.scalars(select(TurnoFijo).where(TurnoFijo.activo)).all()
    for dias in range(DIAS_FIJOS):
        fecha = ahora.date() + timedelta(days=dias)
        for fijo in fijos:
            if not fijo.toca_el(fecha) or turno_empezado(fecha, fijo.hora_inicio, ahora):
                continue
            ya_tuvo = db.session.scalar(select(Turno.id).where(
                Turno.turno_fijo_id == fijo.id,
                Turno.fecha == fecha,
            ))
            if not ya_tuvo:
                crear_turno_fijo(fijo, fecha)


def crear_turno_fijo(fijo, fecha):
    """Lo pone en la primera cancha libre de su tipo. False si están todas ocupadas."""
    canchas = db.session.scalars(
        select(Cancha.id)
        .where(Cancha.tipo_id == fijo.tipo_id, Cancha.activa)
        .order_by(Cancha.nombre)
    ).all()
    for cancha_id in canchas:
        db.session.add(Turno(
            cancha_id=cancha_id, fecha=fecha, hora_inicio=fijo.hora_inicio,
            nombre_cliente=fijo.nombre_cliente,
            telefono_cliente=fijo.telefono_cliente,
            codigo_reserva=generar_codigo(),
            precio=fijo.tipo.precio_para(fijo.hora_inicio),
            monto_sena=fijo.tipo.monto_sena, monto_pagado=0,
            estado=EstadoTurno.CONFIRMADO, turno_fijo_id=fijo.id,
        ))
        try:
            db.session.commit()
            return True
        except IntegrityError:
            db.session.rollback()   # esa cancha está ocupada: probamos la siguiente
    return False

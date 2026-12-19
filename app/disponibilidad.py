from datetime import time

from sqlalchemy import select, update

from app import db
from app.models import EstadoTurno, HorarioAtencion, Turno, Cancha
from app.tiempo import ahora_local, turno_empezado, PLAZO_SENA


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
        .values(estado=EstadoTurno.CANCELADO, cancelado_en=ahora)
    )
    db.session.commit()

def libres_por_tipo(tipo_id, fecha, ahora=None):
    """{hora: [ids de canchas libres]} para las canchas activas de ese tipo."""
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
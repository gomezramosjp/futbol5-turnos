from datetime import time

from sqlalchemy import select

from app import db
from app.models import EstadoTurno, HorarioAtencion, Turno
from app.tiempo import ahora_local, turno_empezado


def horas_disponibles(cancha_id, fecha, ahora=None):
    """Horas (time) libres para reservar esa cancha ese día."""
    if ahora is None:
        ahora = ahora_local()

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
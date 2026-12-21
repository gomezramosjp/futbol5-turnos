from datetime import time, timedelta

from app import db
from app.disponibilidad import cancelar_vencidos
from app.models import Cancha, EstadoTurno, Turno
from app.tiempo import ahora_local


def turno_creado_hace(minutos, fecha, estado=EstadoTurno.PENDIENTE_SENA):
    """Guarda un turno como si lo hubieran reservado hace esos minutos."""
    cancha = db.session.scalar(db.select(Cancha).where(Cancha.nombre == "Cancha 1"))
    turno = Turno(
        cancha_id=cancha.id, fecha=fecha, hora_inicio=time(20),
        nombre_cliente="Juan", telefono_cliente="2644123456",
        codigo_reserva="ABCD2345", precio=20000, monto_sena=5000,
        estado=estado, creado_en=ahora_local() - timedelta(minutes=minutos),
    )
    db.session.add(turno)
    db.session.commit()
    return turno


def test_a_los_16_minutos_se_cancela(tipo, manana):
    turno = turno_creado_hace(16, manana)
    cancelar_vencidos()
    assert turno.estado == EstadoTurno.CANCELADO
    assert turno.motivo_cancelacion == "vencido"


def test_a_los_14_minutos_sigue_pendiente(tipo, manana):
    turno = turno_creado_hace(14, manana)
    cancelar_vencidos()
    assert turno.estado == EstadoTurno.PENDIENTE_SENA


def test_un_turno_senado_no_vence(tipo, manana):
    turno = turno_creado_hace(60, manana, EstadoTurno.SENADO)
    cancelar_vencidos()
    assert turno.estado == EstadoTurno.SENADO
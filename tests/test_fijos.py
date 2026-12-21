from datetime import time

import pytest

from app import db
from app.disponibilidad import generar_fijos
from app.models import EstadoTurno, Turno, TurnoFijo


@pytest.fixture
def fijo(tipo, manana):
    """Un cliente que juega todas las semanas, el día que cae mañana."""
    fijo = TurnoFijo(
        tipo_id=tipo.id, dia_semana=manana.weekday(), hora_inicio=time(21),
        nombre_cliente="Pedro", telefono_cliente="2644123456", desde=manana,
    )
    db.session.add(fijo)
    db.session.commit()
    return fijo


def test_el_fijo_se_genera_una_sola_vez(fijo, manana):
    generar_fijos()
    generar_fijos()
    turnos = db.session.scalars(db.select(Turno)).all()
    assert len(turnos) == 1
    assert turnos[0].fecha == manana
    assert turnos[0].estado == EstadoTurno.CONFIRMADO


def test_un_fijo_cancelado_no_vuelve_a_aparecer(fijo):
    generar_fijos()
    turno = db.session.scalar(db.select(Turno))
    turno.estado = EstadoTurno.CANCELADO    # esta semana no viene
    db.session.commit()

    generar_fijos()
    turnos = db.session.scalars(db.select(Turno)).all()
    assert len(turnos) == 1
    assert turnos[0].estado == EstadoTurno.CANCELADO
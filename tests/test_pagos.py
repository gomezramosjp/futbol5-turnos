from datetime import time

import pytest

from app import db
from app.models import Cancha, EstadoTurno, Turno
from app.pagos import confirmar_pago


class MPFalso:
    """Se hace pasar por el SDK de Mercado Pago, sin internet."""

    def __init__(self):
        self.estado = "created"       # la orden existe, pero nadie la pagó
        self.ordenes_creadas = 0

    def order(self):
        return self

    def payment(self):
        return self

    def create(self, datos):
        self.ordenes_creadas += 1
        return {"status": 201, "response": {
            "id": "ORDEN1", "checkout_url": "https://mp.falso/pagar"}}

    def get(self, orden_id):
        return {"response": {
            "id": orden_id, "status": self.estado,
            "external_reference": "ABCD2345", "total_paid_amount": "5000.00",
            "checkout_url": "https://mp.falso/pagar"}}

    def search(self, filtros):
        return {"response": {"results": []}}


@pytest.fixture
def mp(monkeypatch):
    """Cambia el SDK real por el falso mientras dura el test."""
    falso = MPFalso()
    monkeypatch.setattr("app.pagos.mercadopago.SDK", lambda token: falso)
    return falso


@pytest.fixture
def turno(tipo, manana):
    """Un turno recién reservado, sin señar."""
    cancha = db.session.scalar(db.select(Cancha).where(Cancha.nombre == "Cancha 1"))
    turno = Turno(
        cancha_id=cancha.id, fecha=manana, hora_inicio=time(20),
        nombre_cliente="Juan", telefono_cliente="2644123456",
        codigo_reserva="ABCD2345", precio=20000, monto_sena=5000,
    )
    db.session.add(turno)
    db.session.commit()
    return turno

def test_si_no_pago_sigue_pendiente(mp, cliente, turno):
    cliente.get("/reservar/pagar/ABCD2345")
    confirmar_pago(turno)
    assert turno.estado == EstadoTurno.PENDIENTE_SENA
    assert turno.monto_pagado == 0


def test_la_sena_se_registra_una_sola_vez(mp, cliente, turno):
    cliente.get("/reservar/pagar/ABCD2345")
    mp.estado = "processed"           # el cliente pagó
    confirmar_pago(turno)
    confirmar_pago(turno)             # MP puede avisar dos veces
    assert turno.estado == EstadoTurno.SENADO
    assert turno.monto_pagado == 5000


def test_tocar_pagar_dos_veces_usa_la_misma_orden(mp, cliente, turno):
    cliente.get("/reservar/pagar/ABCD2345")
    cliente.get("/reservar/pagar/ABCD2345")
    assert mp.ordenes_creadas == 1


def test_si_ya_pago_no_se_le_cobra_de_nuevo(mp, cliente, turno):
    cliente.get("/reservar/pagar/ABCD2345")
    mp.estado = "processed"
    cliente.get("/reservar/pagar/ABCD2345")   # vuelve a una pestaña vieja
    assert mp.ordenes_creadas == 1
    assert turno.estado == EstadoTurno.SENADO

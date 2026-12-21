from app import db
from app.models import Turno


def test_reservar_crea_un_turno(cliente, tipo, manana):
    cliente.post(
        f"/reservar/nuevo?tipo_id={tipo.id}&fecha={manana}&hora=20:00",
        data={"nombre": "Juan", "telefono": "2644123456"},
    )

    turnos = db.session.scalars(db.select(Turno)).all()
    assert len(turnos) == 1
    assert turnos[0].nombre_cliente == "Juan"

def reservar(app, tipo, fecha, telefono):
    """Un cliente nuevo (otro navegador) reserva a las 20."""
    app.test_client().post(
        f"/reservar/nuevo?tipo_id={tipo.id}&fecha={fecha}&hora=20:00",
        data={"nombre": "Juan", "telefono": telefono},
    )


def test_dos_clientes_van_a_canchas_distintas(app, tipo, manana):
    reservar(app, tipo, manana, "2644123456")
    reservar(app, tipo, manana, "2644123457")

    turnos = db.session.scalars(db.select(Turno)).all()
    assert len(turnos) == 2
    assert turnos[0].cancha_id != turnos[1].cancha_id


def test_sin_canchas_libres_no_reserva(app, tipo, manana):
    reservar(app, tipo, manana, "2644123456")
    reservar(app, tipo, manana, "2644123457")
    reservar(app, tipo, manana, "2644123458")   # solo hay 2 canchas

    turnos = db.session.scalars(db.select(Turno)).all()
    assert len(turnos) == 2
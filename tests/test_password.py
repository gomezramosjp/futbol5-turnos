import pytest
from werkzeug.security import check_password_hash, generate_password_hash

from app import db
from app.models import Administrador


@pytest.fixture
def admin(cliente):
    """Un admin que ya inició sesión en el navegador de prueba."""
    admin = Administrador(usuario="admin", password_hash=generate_password_hash("vieja123"))
    db.session.add(admin)
    db.session.commit()
    cliente.post("/login", data={"usuario": "admin", "password": "vieja123"})
    return admin


def cambiar(cliente, actual, nueva, repetida):
    cliente.post("/admin/password",
                 data={"actual": actual, "nueva": nueva, "repetida": repetida})


def test_cambia_la_password(cliente, admin):
    cambiar(cliente, "vieja123", "nueva12345", "nueva12345")
    assert check_password_hash(admin.password_hash, "nueva12345")


@pytest.mark.parametrize("actual, nueva, repetida", [
    ("equivocada", "nueva12345", "nueva12345"),   # no sabe la actual
    ("vieja123", "corta", "corta"),               # menos de 8
    ("vieja123", "nueva12345", "otra123456"),     # no coinciden
])
def test_datos_malos_no_cambian_nada(cliente, admin, actual, nueva, repetida):
    cambiar(cliente, actual, nueva, repetida)
    assert check_password_hash(admin.password_hash, "vieja123")

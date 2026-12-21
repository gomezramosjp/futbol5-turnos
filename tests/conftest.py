"""Preparación común a todos los tests. pytest lee este archivo solo."""
import os
from datetime import timedelta

import pytest
from dotenv import load_dotenv
from sqlalchemy.engine import make_url

# --- 1. Apuntar a la base de prueba ANTES de importar la app ---
load_dotenv()
url_test = os.environ.get("TEST_DATABASE_URL", "")
if not url_test:
    pytest.exit("Falta TEST_DATABASE_URL en el .env", returncode=1)
if not (make_url(url_test).database or "").endswith("_test"):
    # Los tests borran todo: nunca pueden correr contra la base real.
    pytest.exit("La base de TEST_DATABASE_URL tiene que terminar en _test", returncode=1)

os.environ["DATABASE_URL"] = url_test
os.environ["MP_ACCESS_TOKEN"] = "token-falso"   # por si un test se escapa a MP
os.environ["PLAZO_SENA_MINUTOS"] = "15"

from app import create_app, db, limiter  # noqa: E402
from app.models import Cancha, HorarioAtencion, TipoCancha  # noqa: E402
from app.tiempo import ahora_local  # noqa: E402


# --- 2. Fixtures: cosas ya preparadas que un test pide por su nombre ---
@pytest.fixture(scope="session")
def app():
    """La app, con las tablas recién creadas. Se arma una sola vez por corrida."""
    app = create_app()
    app.config["TESTING"] = True             # los errores se ven, no quedan en un 500
    app.config["WTF_CSRF_ENABLED"] = False   # los tests no tienen el token del form
    limiter.enabled = False                  # sin tope de 5 reservas por hora
    with app.app_context():
        db.drop_all()
        db.create_all()
    return app


@pytest.fixture(autouse=True)
def base_limpia(app):
    """Antes de CADA test vacía las tablas, así ninguno depende de otro."""
    with app.app_context():
        for tabla in reversed(db.metadata.sorted_tables):
            db.session.execute(tabla.delete())
        db.session.commit()
        yield                                # acá corre el test
        db.session.rollback()


@pytest.fixture
def cliente(app):
    """Un navegador de mentira: cliente.get(...) y cliente.post(...)."""
    return app.test_client()


@pytest.fixture
def tipo():
    """Fútbol 5 con dos canchas, abierto todos los días de 8 a 24."""
    tipo = TipoCancha(nombre="Fútbol 5", precio_hora=20000, monto_sena=5000)
    db.session.add(tipo)
    db.session.flush()                       # le da un id a tipo sin cerrar todo
    db.session.add_all([
        Cancha(nombre="Cancha 1", tipo_id=tipo.id),
        Cancha(nombre="Cancha 2", tipo_id=tipo.id),
    ])
    for dia in range(7):
        db.session.add(HorarioAtencion(dia_semana=dia, hora_apertura=8, hora_cierre=24))
    db.session.commit()
    return tipo


@pytest.fixture
def manana():
    """Siempre mañana, para que el turno nunca haya empezado."""
    return ahora_local().date() + timedelta(days=1)

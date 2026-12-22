# Sistema de turnos para complejos deportivos

Aplicación web para reservar canchas de fútbol 5, fútbol 7 o pádel. El cliente elige día y horario desde el celular y paga la seña con Mercado Pago. El dueño del complejo maneja la agenda, los cobros y las métricas desde un panel.

**[Ver la demo](https://turnos-deportivos.onrender.com)** (los pagos están en modo de prueba)

| Reserva | Seña con Mercado Pago |
|---|---|
| ![Reserva](docs/capturas/reserva.png) | ![Turno apartado, con la cuenta regresiva para pagar la seña](docs/capturas/ticket.png) |
| **Agenda** | **Métricas** |
| ![Agenda](docs/capturas/agenda.png) | ![Métricas](docs/capturas/metricas.png) |

## Funcionalidades

**Para el cliente**
- Reserva sin registrarse: elige tipo de cancha, día y horario, y el sistema le asigna una cancha libre.
- Seña online con Mercado Pago. Si no paga dentro del plazo, el turno se libera.
- Código de reserva para consultar el turno o cancelarlo mientras no esté señado.
- Aviso al complejo por WhatsApp.

**Para el administrador**
- Agenda diaria por tipo de cancha, con el estado de cada turno, buscador y carga manual.
- Registro de señas y pagos parciales.
- Turnos fijos semanales, que se cargan solos en la agenda.
- Tipos de cancha con precio diferenciado para las horas con luz.
- Canchas y horarios de atención configurables.
- Métricas del complejo y código QR para compartir la página de reservas.

## Tecnologías

- **Backend:** Python, Flask, SQLAlchemy y Flask-Migrate (Alembic)
- **Base de datos:** PostgreSQL
- **Frontend:** Jinja2, Pico.css, CSS propio y JavaScript sin frameworks
- **Pagos:** Mercado Pago (API de Orders y webhook)
- **Tests:** pytest
- **Deploy:** Render, con Gunicorn, y base de datos en Neon

## Decisiones técnicas

- **Sin reservas dobles.** Un índice único parcial en PostgreSQL (cancha, fecha y hora, sin contar los cancelados) impide que dos personas ocupen el mismo turno, aunque confirmen a la vez. Si una cancha se ocupa en ese instante, la app prueba con la siguiente libre del mismo tipo.
- **Pagos verificados.** El webhook valida la firma de Mercado Pago, y la app consulta el estado del pago a la API antes de marcar un turno como señado. Si ya hay una orden sin pagar, la reutiliza para no cobrar dos veces.
- **Precio guardado en el turno.** Cambiar las tarifas no modifica las reservas ya hechas.
- **Rápida con mucho historial.** Tres índices en la tabla de turnos evitan recorrerla entera en cada carga. En una prueba local con 165.000 turnos, armar la agenda bajó de 290 ms a 20 ms.
- **Seguridad.** Contraseñas hasheadas, protección CSRF en los formularios y límite de intentos por IP en el login y en las reservas.

## Cómo correrlo en local

Necesitás Python 3.13 o superior y PostgreSQL. Los comandos son para PowerShell.

```powershell
git clone https://github.com/gomezramosjp/turnos-deportivos.git
cd turnos-deportivos

python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt

createdb -U postgres futbol5
copy .env.example .env
```

Completá el `.env` con tu clave de PostgreSQL y una `SECRET_KEY` (podés generarla con `python -c "import secrets; print(secrets.token_hex(32))"`). Después creá las tablas y un administrador, y levantá la app:

```powershell
flask --app app db upgrade
flask --app app crear-admin tu_usuario
flask --app app run --debug
```

La página de reservas queda en `http://localhost:5000` y el panel en `http://localhost:5000/admin`. Para que aparezcan horarios, cargá primero en el panel un tipo de cancha, una cancha y los horarios de atención.

La seña online necesita credenciales de prueba de Mercado Pago. El resto funciona sin ellas.

## Tests

Usan una base aparte, que se vacía en cada corrida. La dirección va en `TEST_DATABASE_URL`, dentro del `.env`.

```powershell
pip install -r requirements-dev.txt
createdb -U postgres futbol5_test
python -m pytest
```

Cubren la asignación de canchas sin turnos repetidos, el vencimiento de la seña, los pagos (con un Mercado Pago simulado) y los turnos fijos.

## Autor

**Juan Pablo Gómez Ramos**, estudiante de la Licenciatura en Sistemas de Información (UNSJ, San Juan, Argentina). [LinkedIn](https://www.linkedin.com/in/jpgramos/)

## Licencia

© 2026 Juan Pablo Gómez Ramos. Todos los derechos reservados. El código se publica como muestra de portfolio y no se permite su uso comercial sin autorización.

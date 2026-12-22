import mercadopago
from app import db, csrf
from app.models import EstadoTurno, Turno
from app.tiempo import PLAZO_SENA, ahora_local
from decimal import Decimal
from flask import current_app, url_for
from flask import Blueprint, abort, request
from mercadopago.webhook import InvalidWebhookSignatureError, WebhookSignatureValidator

bp = Blueprint("pagos", __name__, url_prefix="/pagos")


def crear_link_pago(turno, cancha, monto):
    """Crea la orden en MP y devuelve el link para pagar."""
    sdk = mercadopago.SDK(current_app.config["MP_ACCESS_TOKEN"])
    volver = url_for("reservas.confirmado", codigo=turno.codigo_reserva, _external=True)
    volver_ok = url_for("reservas.confirmado", codigo=turno.codigo_reserva, ok=1, _external=True)
    quedan = turno.creado_en + PLAZO_SENA - ahora_local()
    minutos = max(int(quedan.total_seconds() // 60), 1)
    importe = f"{monto:.2f}"  # Orders pide el monto como texto: "15000.00"
    datos = {
        "type": "online",
        "processing_mode": "manual",
        "total_amount": importe,
        "external_reference": turno.codigo_reserva,
        "items": [{
            "title": f"Seña {cancha.nombre} {turno.fecha:%d/%m} {turno.hora_inicio:%H:%M}",
            "unit_price": importe,
            "quantity": 1,
        }],
        "config": {"online": {
            "success_url": volver_ok, "failure_url": volver, "pending_url": volver,
            "auto_return": "approved",
        }},
        "expiration_time": f"PT{minutos}M",  # ej "PT95M" = vence en 95 minutos
    }
    respuesta = sdk.order().create(datos)
    if respuesta["status"] not in (200, 201):
        raise RuntimeError(f"MP rechazó la orden: {respuesta['response']}")
    orden = respuesta["response"]
    return orden["id"], orden["checkout_url"]
    
def pago_aprobado(turno):
    """Busca en MP un pago aprobado con el código de la reserva (o None)."""
    sdk = mercadopago.SDK(current_app.config["MP_ACCESS_TOKEN"])
    busqueda = sdk.payment().search({"external_reference": turno.codigo_reserva})
    for pago in busqueda["response"].get("results", []):
        if pago.get("status") == "approved":
            return pago
    return None

def link_vigente(turno):
    """Si la orden anterior sigue esperando el pago, devuelve su link."""
    if not turno.mp_order_id:
        return None
    sdk = mercadopago.SDK(current_app.config["MP_ACCESS_TOKEN"])
    orden = sdk.order().get(turno.mp_order_id)["response"]
    if orden.get("status") in ("created", "action_required"):
        return orden.get("checkout_url")   # None si MP no lo devuelve
    return None

def confirmar_pago(turno):
    """Pregunta a MP si la orden está pagada. Si lo está, registra la seña."""
    if not turno.mp_order_id or turno.estado != EstadoTurno.PENDIENTE_SENA:
        return False
    sdk = mercadopago.SDK(current_app.config["MP_ACCESS_TOKEN"])
    orden = sdk.order().get(turno.mp_order_id)["response"]
    pagada = (orden.get("status") == "processed"
              and orden.get("external_reference") == turno.codigo_reserva)
    if not pagada:
        pago = pago_aprobado(turno)
        if pago:
            orden = {"status": "processed",
                     "total_paid_amount": pago["transaction_amount"]}
            pagada = True
    if pagada:
        turno.registrar_pago(Decimal(str(orden["total_paid_amount"])))
        db.session.commit()
    return orden.get("status")   # "processed", "processing", "failed"...

@bp.route("/webhook", methods=["POST"])
@csrf.exempt                      # MP no tiene nuestro token CSRF; lo protege la firma
def webhook():
    data_id = request.args.get("data.id", "")

    # ¿De verdad lo manda Mercado Pago? Verificamos la firma con la clave secreta.
    try:
        WebhookSignatureValidator.validate(
            request.headers.get("x-signature"),
            request.headers.get("x-request-id"),
            data_id.lower(),      # MP firma los ids alfanuméricos en minúscula
            current_app.config["MP_WEBHOOK_SECRET"],
            tolerance_seconds=300,
        )
    except InvalidWebhookSignatureError:
        abort(401)

    if request.args.get("type") == "order" and data_id:
        sdk = mercadopago.SDK(current_app.config["MP_ACCESS_TOKEN"])
        orden = sdk.order().get(data_id)["response"]
        turno = db.session.scalar(
            db.select(Turno).where(Turno.codigo_reserva == orden.get("external_reference"))
        )
        if turno:
            turno.mp_order_id = orden["id"]   # por si tocó "pagar" dos veces
            confirmar_pago(turno)             # la misma función de siempre: no cobra doble
    return "", 200                            # MP necesita un 200 rápido

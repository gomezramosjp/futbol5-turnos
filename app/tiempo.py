import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# Constantes
ZONA_HORARIA = ZoneInfo("America/Argentina/San_Juan")
LIMITE_CANCELACION = timedelta(hours=6)
PLAZO_SENA = timedelta(minutes=int(os.environ.get("PLAZO_SENA_MINUTOS", 15)))

def ahora_local():
    """Fecha y hora actual en San Juan, sin importar dónde corra el servidor."""
    return datetime.now(ZONA_HORARIA)

def inicio_turno(fecha, hora_inicio):
    """Devuelve un datetime con la fecha y hora de inicio del turno."""
    return datetime.combine(fecha, hora_inicio, tzinfo=ZONA_HORARIA)

def turno_empezado(fecha, hora_inicio, ahora=None):
    """True si el turno ya empezó."""
    if ahora is None:
        ahora = ahora_local()
    return inicio_turno(fecha, hora_inicio) <= ahora

def puede_cancelar(fecha, hora_inicio, ahora=None):
    """True si faltan 6 horas o más para el turno."""
    if ahora is None:
        ahora = ahora_local()
    falta = inicio_turno(fecha, hora_inicio) - ahora
    return falta >= LIMITE_CANCELACION

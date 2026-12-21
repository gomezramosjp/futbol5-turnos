from datetime import date, timedelta
 
from flask import Blueprint, render_template, request
from flask_login import login_required
from sqlalchemy import func, true
 
from app import db
from app.disponibilidad import cancelar_vencidos
from app.horarios import DIAS
from app.models import Cancha, EstadoTurno, HorarioAtencion, TipoCancha, Turno
from app.tiempo import ahora_local
from app.validaciones import orden_natural
 
bp = Blueprint("metricas", __name__, url_prefix="/admin/metricas")
 
MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio",
         "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]
 
 
def leer_mes(texto):
    """'2026-12' -> date(2026, 12, 1). Si viene mal, el mes actual."""
    try:
        anio, mes = texto.split("-")
        return date(int(anio), int(mes), 1)
    except (ValueError, AttributeError):
        return ahora_local().date().replace(day=1)
 
 
def mes_siguiente(primero):
    """Primer día del mes que viene (el día 28 + 4 siempre cae en el otro mes)."""
    return (primero.replace(day=28) + timedelta(days=4)).replace(day=1)
 
 
def dias_del_mes(desde, hasta):
    """Cuántos lunes, martes, ... domingos hay entre desde y hasta."""
    veces = [0] * 7
    dia = desde
    while dia < hasta:
        veces[dia.weekday()] += 1
        dia += timedelta(days=1)
    return veces
 
 
@bp.route("/")
@login_required
def ver():
    cancelar_vencidos()
    desde = leer_mes(request.args.get("mes"))
    hasta = mes_siguiente(desde)
    veces = dias_del_mes(desde, hasta)
    horarios = {h.dia_semana: h for h in db.session.scalars(db.select(HorarioAtencion))}
 
    # Tipos con alguna cancha activa. tipo = None quiere decir "Todos"
    tipos = db.session.scalars(
        db.select(TipoCancha)
        .where(TipoCancha.id.in_(db.select(Cancha.tipo_id).where(Cancha.activa)))
        .order_by(TipoCancha.nombre)).all()
    tipo_id = request.args.get("tipo_id", type=int)
    tipo = next((t for t in tipos if t.id == tipo_id), None)
 
    # Filtros que se repiten en todas las consultas
    del_mes = (Turno.fecha >= desde, Turno.fecha < hasta)
    activo = Turno.estado != EstadoTurno.CANCELADO
    if tipo:
        de_tipo = Turno.cancha_id.in_(db.select(Cancha.id).where(Cancha.tipo_id == tipo.id))
        cancha_de_tipo = Cancha.tipo_id == tipo.id
    else:
        de_tipo = cancha_de_tipo = true()   # sin filtro
 
    # 1) Plata que entró por turnos de este mes (aunque después se hayan cancelado)
    cobrado = db.session.scalar(
        db.select(func.coalesce(func.sum(Turno.monto_pagado), 0)).where(*del_mes, de_tipo))
 
    # 2) Lo que falta cobrar de los turnos que siguen en pie
    por_cobrar = db.session.scalar(
        db.select(func.coalesce(func.sum(Turno.precio - Turno.monto_pagado), 0))
        .where(*del_mes, activo, de_tipo))
 
    # 3) Ocupación: turnos tomados / (horas abiertas x canchas activas)
    tomados = db.session.scalar(
        db.select(func.count()).select_from(Turno).where(*del_mes, activo, de_tipo))
    canchas = db.session.scalar(
        db.select(func.count()).select_from(Cancha).where(Cancha.activa, cancha_de_tipo))
    horas = sum(veces[d] * (h.hora_cierre - h.hora_apertura) for d, h in horarios.items())
    capacidad = horas * canchas
    ocupacion = round(tomados * 100 / capacidad) if capacidad else 0
 
    # 4) Cancelados agrupados por motivo: {"vencido": 3, "admin": 1, None: 2}
    cancelados = dict(db.session.execute(
        db.select(Turno.motivo_cancelacion, func.count())
        .where(*del_mes, de_tipo, Turno.estado == EstadoTurno.CANCELADO)
        .group_by(Turno.motivo_cancelacion)).all())
 
    # 5) Turnos tomados por cancha (outerjoin: las canchas sin turnos salen con 0)
    filas = db.session.execute(
        db.select(Cancha.nombre, func.count(Turno.id))
        .outerjoin(Turno, (Turno.cancha_id == Cancha.id) & del_mes[0] & del_mes[1] & activo)
        .where(Cancha.activa, cancha_de_tipo)
        .group_by(Cancha.id, Cancha.nombre)).all()
    filas = sorted(filas, key=lambda fila: orden_natural(fila[0]))
    por_cancha = [(nombre, n, round(n * 100 / horas) if horas else 0) for nombre, n in filas]
 
    # 6) Turnos por día de la semana y hora
    dia_sem = func.extract("isodow", Turno.fecha)      # 1 = lunes ... 7 = domingo
    hora = func.extract("hour", Turno.hora_inicio)
    conteo = {(int(d) - 1, int(h)): n for d, h, n in db.session.execute(
        db.select(dia_sem, hora, func.count())
        .where(*del_mes, activo, de_tipo)
        .group_by(dia_sem, hora))}
 
    grilla = []
    if horarios and canchas:
        primera = min(h.hora_apertura for h in horarios.values())
        ultima = max(h.hora_cierre for h in horarios.values())
        for h in range(primera, ultima):
            fila = []
            for d in range(7):
                abre = horarios.get(d)
                if abre and abre.hora_apertura <= h < abre.hora_cierre:
                    fila.append(round(conteo.get((d, h), 0) * 100 / (veces[d] * canchas)))
                else:
                    fila.append(None)   # cerrado a esa hora
            grilla.append((h, fila))
 
    # 7) Top 10 clientes del mes, agrupados por teléfono
    clientes = db.session.execute(
        db.select(
            func.max(Turno.nombre_cliente),     # el nombre de cualquiera de sus turnos
            Turno.telefono_cliente,
            func.count(),
            func.sum(Turno.monto_pagado),
        )
        .where(*del_mes, activo, de_tipo, Turno.telefono_cliente != "")
        .group_by(Turno.telefono_cliente)
        .order_by(func.count().desc(), func.sum(Turno.monto_pagado).desc())
        .limit(10)).all()
 
    return render_template(
        "metricas/ver.html",
        mes=desde.strftime("%Y-%m"),
        titulo_mes=f"{MESES[desde.month - 1]} {desde.year}",
        anterior=(desde - timedelta(days=1)).strftime("%Y-%m"),
        siguiente=hasta.strftime("%Y-%m"),
        tipos=tipos, tipo=tipo,
        cobrado=cobrado, por_cobrar=por_cobrar,
        tomados=tomados, capacidad=capacidad, ocupacion=ocupacion,
        vencidos=cancelados.get("vencido", 0),
        otros_cancelados=sum(cancelados.values()) - cancelados.get("vencido", 0),
        por_cancha=por_cancha, grilla=grilla, dias=DIAS, clientes=clientes
    )
 
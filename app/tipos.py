from decimal import Decimal, InvalidOperation

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required
from sqlalchemy.exc import IntegrityError

from app import db
from app.models import TipoCancha

bp = Blueprint("tipos", __name__, url_prefix="/admin/tipos")


def leer_form():
    """Lee y valida el form. Devuelve (datos, error)."""
    f = request.form
    try:
        datos = {
            "nombre": f["nombre"].strip(),
            "precio_hora": Decimal(f["precio_hora"]),
            "monto_sena": Decimal(f["monto_sena"]),
            "precio_luz": Decimal(f["precio_luz"]) if f.get("precio_luz") else None,
            "hora_luz": int(f["hora_luz"]) if f.get("hora_luz") else None,
        }
    except (InvalidOperation, ValueError):
        return None, "Precios y hora tienen que ser números."
    precio, sena = datos["precio_hora"], datos["monto_sena"]
    luz, hora = datos["precio_luz"], datos["hora_luz"]
    if not datos["nombre"]:
        return datos, "El nombre es obligatorio."
    if precio <= 0:
        return datos, "El precio tiene que ser mayor a 0."
    if not (0 <= sena <= precio):
        return datos, "La seña tiene que estar entre 0 y el precio."
    if (luz is None) != (hora is None):
        return datos, "Para cobrar con luz cargá el precio y la hora."
    if hora is not None and not (0 <= hora <= 23):
        return datos, "La hora de luz va de 0 a 23."
    if luz is not None and luz < sena:
        return datos, "El precio con luz no puede ser menor que la seña."
    return datos, None


@bp.route("/")
@login_required
def listar():
    tipos = db.session.scalars(db.select(TipoCancha).order_by(TipoCancha.nombre)).all()
    return render_template("tipos/listado.html", tipos=tipos)


@bp.route("/nuevo", methods=["GET", "POST"])
@login_required
def nuevo():
    if request.method == "POST":
        datos, error = leer_form()
        if error:
            flash(error)
        else:
            db.session.add(TipoCancha(**datos))
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("Ya existe un tipo con ese nombre.")
            else:
                flash("Tipo creado.")
                return redirect(url_for("tipos.listar"))
    return render_template("tipos/form.html")


@bp.route("/<int:id>/editar", methods=["GET", "POST"])
@login_required
def editar(id):
    tipo = db.get_or_404(TipoCancha, id)
    if request.method == "POST":
        datos, error = leer_form()
        if error:
            flash(error)
        else:
            for campo, valor in datos.items():
                setattr(tipo, campo, valor)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("Ya existe un tipo con ese nombre.")
            else:
                flash("Precios actualizados.")
                return redirect(url_for("tipos.listar"))
    return render_template("tipos/form.html", tipo=tipo)
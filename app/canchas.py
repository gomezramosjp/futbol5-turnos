from flask_login import login_required
from app import db
from app.models import Cancha
from decimal import Decimal, InvalidOperation
from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError

bp = Blueprint("canchas", __name__, url_prefix="/admin/canchas")

def leer_form():
    """Lee y valida el form. Devuelve (nombre, precio, sena, error)."""
    nombre = request.form["nombre"].strip()
    try:
        precio = Decimal(request.form["precio_hora"])
        sena = Decimal(request.form["monto_sena"])
    except InvalidOperation:
        return nombre, None, None, "Precio y seña tienen que ser números."
    if not nombre:
        return nombre, precio, sena, "El nombre es obligatorio."
    if precio <= 0:
        return nombre, precio, sena, "El precio tiene que ser mayor a 0."
    if not (0 <= sena <= precio):
        return nombre, precio, sena, "La seña tiene que estar entre 0 y el precio."
    return nombre, precio, sena, None

@bp.route("/")
@login_required
def listar():
    canchas = db.session.scalars(
        db.select(Cancha).order_by(Cancha.nombre)
    ).all()
    return render_template("canchas/listado.html", canchas=canchas)

@bp.route("/nueva", methods=["GET", "POST"])
@login_required
def nueva():
    if request.method == "POST":
        nombre, precio, sena, error = leer_form()
        if error:
            flash(error)
        else:
            db.session.add(Cancha(nombre=nombre, precio_hora=precio, monto_sena=sena))
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("Ya existe una cancha con ese nombre.")
            else:
                flash("Cancha creada.")
                return redirect(url_for("canchas.listar"))
    return render_template("canchas/form.html")

@bp.route("/<int:id>/editar", methods=["GET", "POST"])
@login_required
def editar(id):
    cancha = db.get_or_404(Cancha, id)
    if request.method == "POST":
        nombre, precio, sena, error = leer_form()
        if error:
            flash(error)
        else:
            cancha.nombre = nombre
            cancha.precio_hora = precio
            cancha.monto_sena = sena
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("Ya existe una cancha con ese nombre.")
            else:
                flash("Cancha actualizada.")
                return redirect(url_for("canchas.listar"))
    return render_template("canchas/form.html", cancha=cancha)

@bp.route("/<int:id>/cambiar-estado", methods=["POST"])
@login_required
def cambiar_estado(id):
    cancha = db.get_or_404(Cancha, id)
    cancha.activa = not cancha.activa
    db.session.commit()
    if cancha.activa:
        flash(f"{cancha.nombre} reactivada.")
    else:
        flash(f"{cancha.nombre} dada de baja.")
    return redirect(url_for("canchas.listar"))
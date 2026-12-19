from flask_login import login_required
from app import db
from app.models import Cancha, TipoCancha
from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError

bp = Blueprint("canchas", __name__, url_prefix="/admin/canchas")

def leer_form():
    """Lee y valida el form. Devuelve (nombre, tipo_id, error)."""
    nombre = request.form["nombre"].strip()
    tipo_id = request.form.get("tipo_id", type=int)
    if not nombre:
        return nombre, tipo_id, "El nombre es obligatorio."
    if tipo_id is None or db.session.get(TipoCancha, tipo_id) is None:
        return nombre, tipo_id, "Elegí un tipo de cancha."
    return nombre, tipo_id, None


def tipos():
    """Tipos para el select del form."""
    return db.session.scalars(db.select(TipoCancha).order_by(TipoCancha.nombre)).all()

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
        nombre, tipo_id, error = leer_form()
        if error:
            flash(error)
        else:
            db.session.add(Cancha(nombre=nombre, tipo_id=tipo_id))
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("Ya existe una cancha con ese nombre.")
            else:
                flash("Cancha creada.")
                return redirect(url_for("canchas.listar"))
    return render_template("canchas/form.html", tipos=tipos())

@bp.route("/<int:id>/editar", methods=["GET", "POST"])
@login_required
def editar(id):
    cancha = db.get_or_404(Cancha, id)
    if request.method == "POST":
        nombre, tipo_id, error = leer_form()
        if error:
            flash(error)
        else:
            cancha.nombre = nombre
            cancha.tipo_id = tipo_id
            cancha.monto_sena = sena
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("Ya existe una cancha con ese nombre.")
            else:
                flash("Cancha actualizada.")
                return redirect(url_for("canchas.listar"))
    return render_template("canchas/form.html", cancha=cancha, tipos=tipos())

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
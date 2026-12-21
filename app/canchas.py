from flask_login import login_required
from app import db
from app.models import Cancha, TipoCancha
from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError
from app.validaciones import limpiar_nombre_cancha, orden_natural
 
bp = Blueprint("canchas", __name__, url_prefix="/admin/canchas")
 
def leer_form():
    """Lee y valida el form. Devuelve (nombre, tipo_id, error)."""
    nombre = limpiar_nombre_cancha(request.form.get("nombre", ""))
    tipo_id = request.form.get("tipo_id", type=int)
    if not nombre:
        return nombre, tipo_id, "El nombre es obligatorio."
    if tipo_id is None or db.session.get(TipoCancha, tipo_id) is None:
        return nombre, tipo_id, "Elegí un tipo de cancha."
    return nombre, tipo_id, None
 
 
def tipos():
    """Tipos para el select del form."""
    return db.session.scalars(db.select(TipoCancha).order_by(TipoCancha.nombre)).all()
 
 
def nombre_sugerido():
    """'Cancha N' con el primer número que no esté usado."""
    usados = {nombre.lower() for nombre in db.session.scalars(db.select(Cancha.nombre))}
    n = 1
    while f"cancha {n}" in usados:
        n += 1
    return f"Cancha {n}"
 
 
@bp.route("/")
@login_required
def listar():
    canchas = db.session.scalars(db.select(Cancha)).all()
    # Los tipos que tienen alguna cancha, aunque esté inactiva
    tipos_usados = sorted({c.tipo for c in canchas}, key=lambda t: orden_natural(t.nombre))
 
    # tipo = None quiere decir "Todas"
    tipo_id = request.args.get("tipo_id", type=int)
    tipo = next((t for t in tipos_usados if t.id == tipo_id), None)
    if tipo:
        canchas = [c for c in canchas if c.tipo_id == tipo.id]
 
    # Primero por tipo y, dentro de cada tipo, por nombre
    canchas = sorted(canchas, key=lambda c: (orden_natural(c.tipo.nombre), orden_natural(c.nombre)))
    return render_template("canchas/listado.html", canchas=canchas,
                           tipos=tipos_usados, tipo=tipo)
 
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
    return render_template("canchas/form.html", tipos=tipos(), sugerido=nombre_sugerido())
 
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
    # Vuelve a la misma píldora en la que estaba
    return redirect(url_for("canchas.listar", tipo_id=request.args.get("tipo_id", type=int)))
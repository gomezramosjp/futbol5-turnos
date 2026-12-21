import segno
from markupsafe import Markup
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash
from app import db, limiter
from app.models import Administrador


bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def login():
    if request.method == "POST":
        usuario = request.form["usuario"]
        password = request.form["password"]
        admin = db.session.scalar(db.select(Administrador).filter_by(usuario=usuario))
        if admin and check_password_hash(admin.password_hash, password):
            login_user(admin)
            return redirect(url_for("auth.panel"))
        flash("Usuario o contraseña incorrectos.")
    return render_template("login.html")

@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    return redirect(url_for("auth.login"))

@bp.route("/admin")
@login_required
def panel():
    return render_template("panel.html")

@bp.route("/admin/password", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
@login_required
def cambiar_password():
    if request.method == "POST":
        actual = request.form["actual"]
        nueva = request.form["nueva"]
        if not check_password_hash(current_user.password_hash, actual):
            flash("La contraseña actual no es correcta.")
        elif len(nueva) < 8:
            flash("La nueva tiene que tener al menos 8 caracteres.")
        elif nueva != request.form["repetida"]:
            flash("Las contraseñas nuevas no coinciden.")
        elif nueva == actual:
            flash("La nueva tiene que ser distinta de la actual.")
        else:
            current_user.password_hash = generate_password_hash(nueva)
            db.session.commit()
            flash("Listo, cambiaste tu contraseña.")
            return redirect(url_for("auth.panel"))
    return render_template("password.html")

@bp.route("/admin/qr")
@login_required
def qr():
    url = url_for("reservas.elegir", _external=True)
    codigo = segno.make(url, error="m")
    svg = codigo.svg_inline(scale=8, border=2, dark="#1f2937", omitsize=True)
    return render_template("qr.html", url=url, svg=Markup(svg))
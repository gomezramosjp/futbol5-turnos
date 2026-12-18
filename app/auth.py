from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required, login_user, logout_user
from werkzeug.security import check_password_hash
from app import db
from app.models import Administrador

bp = Blueprint("auth", __name__)

@bp.route("/login", methods=["GET", "POST"])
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
    return "Panel del admin (provisorio)"
import os

from dotenv import load_dotenv
from flask import Flask, flash, redirect, url_for, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy.orm import DeclarativeBase
from werkzeug.middleware.proxy_fix import ProxyFix




load_dotenv()


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)
migrate = Migrate()
login_manager = LoginManager()
csrf = CSRFProtect()
limiter = Limiter(key_func=get_remote_address, storage_uri="memory://")  
  



def create_app():
    app = Flask(__name__)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ["DATABASE_URL"]
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}
    db.init_app(app)
    migrate.init_app(app, db)
    app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
    app.config["NOMBRE_COMPLEJO"] = os.environ.get("NOMBRE_COMPLEJO", "Fútbol 5")
    app.config["WHATSAPP_COMPLEJO"] = os.environ.get("WHATSAPP_COMPLEJO", "")
    app.config["MP_ACCESS_TOKEN"] = os.environ.get("MP_ACCESS_TOKEN", "")
    app.config["MP_WEBHOOK_SECRET"] = os.environ.get("MP_WEBHOOK_SECRET", "")
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)


    @app.errorhandler(429)
    def demasiados_pedidos(e):
        if request.endpoint in ("auth.login", "auth.cambiar_password"):
            flash("Demasiados intentos. Esperá un minuto y probá de nuevo.")
            return redirect(url_for(request.endpoint))
        flash("Hiciste muchas reservas seguidas. Probá de nuevo más tarde.")
        return redirect(url_for("reservas.elegir"))

    from app import models, pagos  # noqa: F401
    from app.comandos import crear_admin
    from app.agenda import bp as agenda_bp
    from app.auth import bp as auth_bp
    from app.canchas import bp as canchas_bp
    from app.horarios import bp as horarios_bp
    from app.fijos import bp as fijos_bp
    from app.tiempo import ahora_local
    from app.tipos import bp as tipos_bp
    from app.reservas import bp as reservas_bp
    from app.metricas import bp as metricas_bp
    
    
    app.register_blueprint(metricas_bp)
    app.register_blueprint(pagos.bp)
    app.register_blueprint(agenda_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(canchas_bp)
    app.register_blueprint(horarios_bp)
    app.register_blueprint(fijos_bp)
    app.register_blueprint(tipos_bp)
    app.register_blueprint(reservas_bp)
    login_manager.login_view = "auth.login"
    app.cli.add_command(crear_admin)

    @app.route("/")
    def inicio():
        return redirect(url_for("reservas.elegir"))

    @app.template_filter("pesos")
    def pesos(valor):
        return "$" + f"{valor:,.0f}".replace(",", ".")

    @app.context_processor
    def datos_globales():
        return {"anio": ahora_local().year}

    return app
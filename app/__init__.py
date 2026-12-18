import os
from dotenv import load_dotenv
from flask import Flask, app
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase

from flask_login import LoginManager
login_manager = LoginManager()

load_dotenv()


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)
migrate = Migrate()
login_manager = LoginManager()          



def create_app():
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ["DATABASE_URL"]
    db.init_app(app)
    migrate.init_app(app, db)
    app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
    login_manager.init_app(app)

    from app import models  # noqa: F401
    from app.comandos import crear_admin
    from app.agenda import bp as agenda_bp
    from app.auth import bp as auth_bp
    from app.canchas import bp as canchas_bp
    from app.horarios import bp as horarios_bp
    from app.reservas import bp as reservas_bp

    app.register_blueprint(agenda_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(canchas_bp)
    app.register_blueprint(horarios_bp)
    app.register_blueprint(reservas_bp)
    login_manager.login_view = "auth.login"
    app.cli.add_command(crear_admin)

    return app
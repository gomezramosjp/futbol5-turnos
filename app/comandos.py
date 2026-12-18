import click
from werkzeug.security import generate_password_hash
from app import db
from app.models import Administrador

@click.command("crear-admin")
@click.argument("usuario")
@click.password_option()
def crear_admin(usuario, password):
    """Crea un administrador con la contraseña hasheada."""
    existe = db.session.scalar(db.select(Administrador).filter_by(usuario=usuario))
    if existe:
        click.echo(f"Ya existe el admin '{usuario}'.")
        return
    admin = Administrador(usuario=usuario, password_hash=generate_password_hash(password))
    db.session.add(admin)
    db.session.commit()
    click.echo(f"Admin '{usuario}' creado.")
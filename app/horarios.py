from flask import Blueprint, render_template, abort, flash, redirect, request, url_for
from flask_login import login_required
from app import db
from app.models import HorarioAtencion, Turno, EstadoTurno
from app.tiempo import ahora_local

bp = Blueprint("horarios", __name__, url_prefix="/admin/horarios")

DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]

@bp.route("/")
@login_required
def listar():
    horarios = db.session.scalars(db.select(HorarioAtencion)).all()
    por_dia = {h.dia_semana: h for h in horarios}
    return render_template("horarios/listado.html", dias=DIAS, por_dia=por_dia)

@bp.route("/<int:dia>/editar", methods=["GET", "POST"])
@login_required
def editar(dia):
    if not 0 <= dia <= 6:
        abort(404)
    horario = db.session.scalar(
        db.select(HorarioAtencion).filter_by(dia_semana=dia)
    )
    if request.method == "POST":
        try:
            apertura = int(request.form["hora_apertura"])
            cierre = int(request.form["hora_cierre"])
        except ValueError:
            flash("Las horas tienen que ser números enteros.")
        else:
            if not (0 <= apertura < cierre <= 24):
                flash("La apertura tiene que ser antes del cierre, entre 0 y 24.")
            else:
                if horario is None:
                    horario = HorarioAtencion(dia_semana=dia)
                    db.session.add(horario)
                horario.hora_apertura = apertura
                horario.hora_cierre = cierre
                db.session.commit()
                flash(f"Horario del {DIAS[dia]} guardado.")
                return redirect(url_for("horarios.listar"))
    return render_template("horarios/form.html", nombre=DIAS[dia], horario=horario)

@bp.route("/<int:dia>/cerrar", methods=["POST"])
@login_required
def cerrar(dia):
    if not 0 <= dia <= 6:
        abort(404)
    hoy = ahora_local().date()
    futuros = db.session.scalars(
        db.select(Turno).where(
            Turno.fecha >= hoy,
            Turno.estado != EstadoTurno.CANCELADO,
        )
    )
    afectados = [t for t in futuros if t.fecha.weekday() == dia]
    if afectados:
        flash(f"No se puede cerrar el {DIAS[dia]}: hay {len(afectados)} "
              "turno(s) reservado(s). Cancelalos desde la agenda primero.")
        return redirect(url_for("horarios.listar"))
    horario = db.session.scalar(
        db.select(HorarioAtencion).filter_by(dia_semana=dia)
    )
    if horario is not None:
        db.session.delete(horario)
        db.session.commit()
    flash(f"El {DIAS[dia]} queda cerrado.")
    return redirect(url_for("horarios.listar"))
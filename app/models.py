import enum
from app import db, login_manager
from datetime import date, datetime, time
from decimal import Decimal
from flask_login import UserMixin
from typing import Optional

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, SmallInteger, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app import db


class Cancha(db.Model):
    __tablename__ = "canchas"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(50), unique=True)
    precio_hora: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    monto_sena: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    activa: Mapped[bool] = mapped_column(default=True)

    __table_args__ = (
        CheckConstraint("precio_hora > 0", name="ck_cancha_precio_positivo"),
        CheckConstraint(
            "monto_sena >= 0 AND monto_sena <= precio_hora",
            name="ck_cancha_sena_valida",
        ),
    )

class HorarioAtencion(db.Model):
    __tablename__ = "horarios_atencion"
    id: Mapped[int] = mapped_column(primary_key=True)
    dia_semana: Mapped[int] = mapped_column(SmallInteger, unique=True)
    hora_apertura: Mapped[int] = mapped_column(SmallInteger)
    hora_cierre: Mapped[int] = mapped_column(SmallInteger)

    __table_args__ = (
        CheckConstraint("hora_apertura >= 0 AND hora_apertura <= 23", name="ck_horario_apertura_valida"),
        CheckConstraint("hora_cierre >= 1 AND hora_cierre <= 24", name="ck_horario_cierre_valida"),
        CheckConstraint("hora_apertura < hora_cierre", name="ck_horario_apertura_menor_cierre"),
        CheckConstraint("dia_semana BETWEEN 0 AND 6", name="ck_horario_dia_valido"),
        )

class Administrador(UserMixin, db.Model):
    __tablename__ = "administradores"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario: Mapped[str] = mapped_column(String(50),unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    __table_args__ = (
        CheckConstraint("usuario <> ''", name="ck_administrador_usuario_no_vacio"),
    )
@login_manager.user_loader
def cargar_admin(admin_id):
    return db.session.get(Administrador, int(admin_id))

class EstadoTurno(enum.Enum):
    PENDIENTE_SENA = "PENDIENTE_SENA"
    SENADO = "SENADO"
    PAGADO = "PAGADO"
    CANCELADO = "CANCELADO"

    @property
    def etiqueta(self):
        return {
            "PENDIENTE_SENA": "Pendiente de seña",
            "SENADO": "Señado",
            "PAGADO": "Pagado",
            "CANCELADO": "Cancelado",
        }[self.value]
    
class Turno(db.Model):
    __tablename__ = "turnos"

    id: Mapped[int] = mapped_column(primary_key=True)
    cancha_id: Mapped[int] = mapped_column(ForeignKey("canchas.id"))
    fecha: Mapped[date] = mapped_column()
    hora_inicio: Mapped[time] = mapped_column()
    nombre_cliente: Mapped[str] = mapped_column(String(100))
    telefono_cliente: Mapped[str] = mapped_column(String(20))
    codigo_reserva: Mapped[str] = mapped_column(String(12), unique=True)
    precio: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    monto_sena: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    estado: Mapped[EstadoTurno] = mapped_column(default=EstadoTurno.PENDIENTE_SENA)
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    cancelado_en: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        Index(
            "uq_turno_activo",
            "cancha_id", "fecha", "hora_inicio",
            unique=True,
            postgresql_where=text("estado <> 'CANCELADO'"),
        ),
        CheckConstraint("precio > 0", name="ck_turno_precio_positivo"),
        CheckConstraint(
            "monto_sena >= 0 AND monto_sena <= precio",
            name="ck_turno_sena_valida",
        ),
        CheckConstraint(
            "EXTRACT(MINUTE FROM hora_inicio) = 0 AND EXTRACT(SECOND FROM hora_inicio) = 0",
            name="ck_turno_hora_en_punto",
        ),
    )




                                      




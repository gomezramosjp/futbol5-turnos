import enum
from app import db, login_manager
from app.tiempo import PLAZO_SENA, ZONA_HORARIA
from datetime import date, datetime, time
from decimal import Decimal
from flask_login import UserMixin
from typing import Optional
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, SmallInteger, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

class TipoCancha(db.Model):
    __tablename__ = "tipos_cancha"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(30), unique=True)
    precio_hora: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    monto_sena: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    precio_luz: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2))
    hora_luz: Mapped[Optional[int]] = mapped_column(SmallInteger)

    __table_args__ = (
        CheckConstraint("precio_hora > 0", name="ck_tipo_precio_positivo"),
        CheckConstraint("monto_sena >= 0 AND monto_sena <= precio_hora", name="ck_tipo_sena_valida"),
        CheckConstraint("(precio_luz IS NULL) = (hora_luz IS NULL)", name="ck_tipo_luz_completa"),
        CheckConstraint("hora_luz BETWEEN 0 AND 23", name="ck_tipo_hora_luz_valida"),
        CheckConstraint("precio_luz >= monto_sena", name="ck_tipo_sena_valida_luz"),
    )

    def precio_para(self, hora):
        """Precio del turno que empieza a esa hora (un time)."""
        if self.hora_luz is not None and hora.hour >= self.hora_luz:
            return self.precio_luz
        return self.precio_hora

class Cancha(db.Model):
    __tablename__ = "canchas"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(50), unique=True)
    activa: Mapped[bool] = mapped_column(default=True)
    tipo_id: Mapped[int] = mapped_column(ForeignKey("tipos_cancha.id"))
    tipo: Mapped["TipoCancha"] = relationship()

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
    CONFIRMADO = "CONFIRMADO"

    @property
    def etiqueta(self):
        return {
            "PENDIENTE_SENA": "Pendiente de seña",
            "SENADO": "Señado",
            "PAGADO": "Pagado",
            "CANCELADO": "Cancelado",
            "CONFIRMADO": "Confirmado",
        }[self.value]

class TurnoFijo(db.Model):
    __tablename__ = "turnos_fijos"

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo_id: Mapped[int] = mapped_column(ForeignKey("tipos_cancha.id"))
    dia_semana: Mapped[int] = mapped_column(SmallInteger)
    hora_inicio: Mapped[time] = mapped_column()
    nombre_cliente: Mapped[str] = mapped_column(String(100))
    telefono_cliente: Mapped[str] = mapped_column(String(20))
    desde: Mapped[date] = mapped_column()
    hasta: Mapped[Optional[date]] = mapped_column()
    activo: Mapped[bool] = mapped_column(default=True)
    tipo: Mapped["TipoCancha"] = relationship()

    __table_args__ = (
        CheckConstraint("dia_semana BETWEEN 0 AND 6", name="ck_turno_fijo_dia_valido"),
        CheckConstraint("hasta IS NULL OR hasta >= desde", name="ck_turno_fijo_rango_valido"),
        CheckConstraint(
            "EXTRACT(MINUTE FROM hora_inicio) = 0",
            name="ck_turno_fijo_hora_en_punto",
        ),
    )

    def toca_el(self, fecha):
        """True si ese día se juega este fijo."""
        return (fecha.weekday() == self.dia_semana
                and fecha >= self.desde
                and (self.hasta is None or fecha <= self.hasta))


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
    monto_pagado: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, server_default="0")
    estado: Mapped[EstadoTurno] = mapped_column(default=EstadoTurno.PENDIENTE_SENA)
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now())
    cancelado_en: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    motivo_cancelacion: Mapped[Optional[str]] = mapped_column(String(10))
    mp_order_id: Mapped[Optional[str]] = mapped_column(String(64))
    turno_fijo_id: Mapped[Optional[int]] = mapped_column(ForeignKey("turnos_fijos.id"))

    __table_args__ = (
        Index(
            "uq_turno_activo",
            "cancha_id", "fecha", "hora_inicio",
            unique=True,
            postgresql_where=text("estado <> 'CANCELADO'"),
        ),
        Index("ix_turno_fecha", "fecha"),                          # agenda y métricas
        Index("ix_turno_fijo_fecha", "turno_fijo_id", "fecha"),    # ¿este fijo ya se cargó?
        Index("ix_turno_pendiente", "creado_en",                   # señas vencidas
            postgresql_where=text("estado = 'PENDIENTE_SENA'")),
        CheckConstraint("precio > 0", name="ck_turno_precio_positivo"),
        CheckConstraint(
            "monto_sena >= 0 AND monto_sena <= precio",
            name="ck_turno_sena_valida",
        ),
        CheckConstraint(
            "EXTRACT(MINUTE FROM hora_inicio) = 0 AND EXTRACT(SECOND FROM hora_inicio) = 0",
            name="ck_turno_hora_en_punto",
        ),
        CheckConstraint(
            "monto_pagado >= 0 AND monto_pagado <= precio",
            name="ck_turno_pagado_valido",
        ),
    )




    @property
    def resta(self):
        return self.precio - self.monto_pagado

    def registrar_pago(self, monto):
        """Suma un pago y actualiza el estado solo."""
        self.monto_pagado += monto
        if self.monto_pagado >= self.precio:
            self.estado = EstadoTurno.PAGADO
        elif self.monto_pagado >= self.monto_sena:
            self.estado = EstadoTurno.SENADO

    @property
    def vence_sena(self):
        """Hasta cuándo puede señar, en hora de San Juan."""
        return (self.creado_en + PLAZO_SENA).astimezone(ZONA_HORARIA)




                                      




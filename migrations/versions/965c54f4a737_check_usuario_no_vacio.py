"""check usuario no vacio

Revision ID: 965c54f4a737
Revises: 17edb9d35e91
Create Date: 2026-12-18 21:11:33.175445

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '965c54f4a737'
down_revision = '17edb9d35e91'
branch_labels = None
depends_on = None

def upgrade():
    op.create_check_constraint(
        "ck_administrador_usuario_no_vacio", "administradores", "usuario <> ''"
    )

def downgrade():
    op.drop_constraint(
        "ck_administrador_usuario_no_vacio", "administradores", type_="check"
    )

"""Estado confirmado

Revision ID: fb19282def86
Revises: 384d2f9dd9d1
Create Date: 2026-12-20 22:13:19.737644

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'fb19282def86'
down_revision = '384d2f9dd9d1'
branch_labels = None
depends_on = None

def upgrade():
    op.execute("ALTER TYPE estadoturno ADD VALUE IF NOT EXISTS 'CONFIRMADO'")

def downgrade():
    pass  # Postgres no permite sacar valores de un enum


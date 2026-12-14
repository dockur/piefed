"""add oidc_id

Revision ID: e6ea4ce3de03
Revises: 0eca14cdb042
Create Date: 2026-12-15 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'e6ea4ce3de03'
down_revision = '0eca14cdb042'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.add_column(sa.Column('oidc_id', sa.String(length=255), nullable=True))
        batch_op.create_index(batch_op.f('ix_user_oidc_id'), ['oidc_id'], unique=True)


def downgrade():
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_user_oidc_id'))
        batch_op.drop_column('oidc_id')

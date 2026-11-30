"""add payments

Revision ID: 9c9c5c418b2c
Revises: b317d32dd911
Create Date: 2026-11-30 20:53:04.771874

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision: str = '9c9c5c418b2c'
down_revision: Union[str, Sequence[str], None] = 'b317d32dd911'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('payment',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('paid_at', sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    # SQLite can't add a foreign key to an existing table, so batch mode rebuilds it
    with op.batch_alter_table('job') as batch_op:
        batch_op.add_column(sa.Column('payment_id', sa.Integer(), nullable=True))
        batch_op.create_index('ix_job_payment_id', ['payment_id'], unique=False)
        batch_op.create_foreign_key('fk_job_payment_id_payment', 'payment', ['payment_id'], ['id'])


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('job') as batch_op:
        batch_op.drop_constraint('fk_job_payment_id_payment', type_='foreignkey')
        batch_op.drop_index('ix_job_payment_id')
        batch_op.drop_column('payment_id')
    op.drop_table('payment')

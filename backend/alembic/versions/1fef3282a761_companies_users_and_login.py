"""companies users and login

Revision ID: 1fef3282a761
Revises: dabe42768809
Create Date: 2026-11-30 22:18:29.799853

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision: str = '1fef3282a761'
down_revision: Union[str, Sequence[str], None] = 'dabe42768809'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Start fresh (agreed): existing rows have no owner, so they are removed.
    # A backup of the database was taken before this migration was applied.
    for table in ('jobdetail', 'job', 'payment', 'quickprice', 'saveddetail'):
        op.execute(f'DELETE FROM {table}')

    op.create_table('company',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('name_key', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('created_at', sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('company', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_company_name_key'), ['name_key'], unique=True)

    op.create_table('user',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('company_id', sa.Integer(), nullable=False),
    sa.Column('username', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('username_key', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('email', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('role', sa.Enum('ADMIN', 'WORKER', name='role'), nullable=False),
    sa.Column('created_at', sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['company_id'], ['company.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('company_id', 'username_key', name='uq_user_company_username')
    )
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_user_company_id'), ['company_id'], unique=False)

    op.create_table('authtoken',
    sa.Column('token', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('created_at', sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['user.id'], ),
    sa.PrimaryKeyConstraint('token')
    )
    with op.batch_alter_table('authtoken', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_authtoken_user_id'), ['user_id'], unique=False)

    with op.batch_alter_table('job', schema=None) as batch_op:
        batch_op.add_column(sa.Column('worker_id', sa.Integer(), nullable=False))
        batch_op.create_index(batch_op.f('ix_job_worker_id'), ['worker_id'], unique=False)
        batch_op.create_foreign_key('fk_job_worker_id_user', 'user', ['worker_id'], ['id'])

    with op.batch_alter_table('payment', schema=None) as batch_op:
        batch_op.add_column(sa.Column('worker_id', sa.Integer(), nullable=False))
        batch_op.create_index(batch_op.f('ix_payment_worker_id'), ['worker_id'], unique=False)
        batch_op.create_foreign_key('fk_payment_worker_id_user', 'user', ['worker_id'], ['id'])

    with op.batch_alter_table('quickprice', schema=None) as batch_op:
        batch_op.add_column(sa.Column('user_id', sa.Integer(), nullable=False))
        batch_op.create_index(batch_op.f('ix_quickprice_user_id'), ['user_id'], unique=False)
        batch_op.create_foreign_key('fk_quickprice_user_id_user', 'user', ['user_id'], ['id'])

    with op.batch_alter_table('saveddetail', schema=None) as batch_op:
        batch_op.add_column(sa.Column('user_id', sa.Integer(), nullable=False))
        batch_op.create_index(batch_op.f('ix_saveddetail_user_id'), ['user_id'], unique=False)
        batch_op.create_foreign_key('fk_saveddetail_user_id_user', 'user', ['user_id'], ['id'])



def downgrade() -> None:
    """Downgrade schema."""
    # Rows belong to users that are about to be dropped, so they are removed too
    for table in ('jobdetail', 'job', 'payment', 'quickprice', 'saveddetail'):
        op.execute(f'DELETE FROM {table}')

    with op.batch_alter_table('saveddetail', schema=None) as batch_op:
        batch_op.drop_constraint('fk_saveddetail_user_id_user', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_saveddetail_user_id'))
        batch_op.drop_column('user_id')

    with op.batch_alter_table('quickprice', schema=None) as batch_op:
        batch_op.drop_constraint('fk_quickprice_user_id_user', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_quickprice_user_id'))
        batch_op.drop_column('user_id')

    with op.batch_alter_table('payment', schema=None) as batch_op:
        batch_op.drop_constraint('fk_payment_worker_id_user', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_payment_worker_id'))
        batch_op.drop_column('worker_id')

    with op.batch_alter_table('job', schema=None) as batch_op:
        batch_op.drop_constraint('fk_job_worker_id_user', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_job_worker_id'))
        batch_op.drop_column('worker_id')

    with op.batch_alter_table('authtoken', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_authtoken_user_id'))

    op.drop_table('authtoken')
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_user_company_id'))

    op.drop_table('user')
    with op.batch_alter_table('company', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_company_name_key'))

    op.drop_table('company')

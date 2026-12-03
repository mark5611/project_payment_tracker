"""worker accounts and memberships

Workers become accounts of their own that join companies through invites (membership table).
Usernames become unique across the app. Jobs and payments record their company.
Existing data is converted: each worker gets a membership in their old company.

Revision ID: 6e1a9c3f7b20
Revises: 4b7d2e9a1c05
Create Date: 2026-12-03 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision: str = '6e1a9c3f7b20'
down_revision: Union[str, Sequence[str], None] = '4b7d2e9a1c05'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    connection = op.get_bind()
    clash = connection.execute(sa.text(
        "SELECT username_key FROM user GROUP BY username_key HAVING COUNT(*) > 1"
    )).first()
    if clash is not None:
        raise RuntimeError(f"Two accounts share the username {clash[0]!r}; rename one before upgrading.")

    op.create_table('membership',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('company_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('status', sa.Enum('INVITED', 'ACTIVE', 'REFUSED', 'LEFT', 'REMOVED', 'CANCELLED', name='membershipstatus'), nullable=False),
        sa.Column('invited_at', sa.DateTime(), nullable=False),
        sa.Column('reminded_at', sa.DateTime(), nullable=True),
        sa.Column('responded_at', sa.DateTime(), nullable=True),
        sa.Column('joined_at', sa.DateTime(), nullable=True),
        sa.Column('blocked', sa.Boolean(), server_default='0', nullable=False),
        sa.ForeignKeyConstraint(['company_id'], ['company.id'], ),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('company_id', 'user_id', name='uq_membership_company_user')
    )
    with op.batch_alter_table('membership', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_membership_company_id'), ['company_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_membership_user_id'), ['user_id'], unique=False)

    op.create_table('passwordreset',
        sa.Column('token_hash', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ),
        sa.PrimaryKeyConstraint('token_hash')
    )
    with op.batch_alter_table('passwordreset', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_passwordreset_user_id'), ['user_id'], unique=False)

    # Jobs and payments: the company is the worker's old company
    with op.batch_alter_table('job', schema=None) as batch_op:
        batch_op.add_column(sa.Column('company_id', sa.Integer(), nullable=True))
    with op.batch_alter_table('payment', schema=None) as batch_op:
        batch_op.add_column(sa.Column('company_id', sa.Integer(), nullable=True))
    op.execute("UPDATE job SET company_id = (SELECT company_id FROM user WHERE user.id = job.worker_id)")
    op.execute("UPDATE payment SET company_id = (SELECT company_id FROM user WHERE user.id = payment.worker_id)")
    with op.batch_alter_table('job', schema=None) as batch_op:
        batch_op.alter_column('company_id', existing_type=sa.Integer(), nullable=False)
        batch_op.create_index(batch_op.f('ix_job_company_id'), ['company_id'], unique=False)
        batch_op.create_foreign_key('fk_job_company_id_company', 'company', ['company_id'], ['id'])
    with op.batch_alter_table('payment', schema=None) as batch_op:
        batch_op.alter_column('company_id', existing_type=sa.Integer(), nullable=False)
        batch_op.create_index(batch_op.f('ix_payment_company_id'), ['company_id'], unique=False)
        batch_op.create_foreign_key('fk_payment_company_id_company', 'company', ['company_id'], ['id'])

    # Every worker joins their old company (removed workers keep a "removed" membership)
    op.execute(
        "INSERT INTO membership (company_id, user_id, status, invited_at, responded_at, joined_at, blocked) "
        "SELECT company_id, id, CASE WHEN active THEN 'ACTIVE' ELSE 'REMOVED' END, created_at, created_at, created_at, 0 "
        "FROM user WHERE role = 'WORKER'"
    )

    # Workers no longer belong to one company; usernames are unique across the app
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.drop_constraint('uq_user_company_username', type_='unique')
        batch_op.alter_column('company_id', existing_type=sa.Integer(), nullable=True)
        batch_op.create_index(batch_op.f('ix_user_username_key'), ['username_key'], unique=True)
    op.execute("UPDATE user SET company_id = NULL, active = 1 WHERE role = 'WORKER'")


def downgrade() -> None:
    """Downgrade schema (only works while every worker is in exactly one company)."""
    op.execute(
        "UPDATE user SET company_id = (SELECT company_id FROM membership WHERE membership.user_id = user.id LIMIT 1) "
        "WHERE role = 'WORKER'"
    )
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_user_username_key'))
        batch_op.alter_column('company_id', existing_type=sa.Integer(), nullable=False)
        batch_op.create_unique_constraint('uq_user_company_username', ['company_id', 'username_key'])
    with op.batch_alter_table('payment', schema=None) as batch_op:
        batch_op.drop_constraint('fk_payment_company_id_company', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_payment_company_id'))
        batch_op.drop_column('company_id')
    with op.batch_alter_table('job', schema=None) as batch_op:
        batch_op.drop_constraint('fk_job_company_id_company', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_job_company_id'))
        batch_op.drop_column('company_id')
    op.drop_table('passwordreset')
    op.drop_table('membership')

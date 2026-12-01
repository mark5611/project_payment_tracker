"""user passwords

Adds User.password_hash (scrypt). Existing users have none yet; they choose one at their next login,
or, if already logged in, when the app asks them to.

Revision ID: d8e3f1a6b2c4
Revises: c41a7e2d9f10
Create Date: 2026-12-01 14:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision: str = 'd8e3f1a6b2c4'
down_revision: Union[str, Sequence[str], None] = 'c41a7e2d9f10'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.add_column(sa.Column('password_hash', sqlmodel.sql.sqltypes.AutoString(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.drop_column('password_hash')

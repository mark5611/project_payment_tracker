"""hashed, rotating tokens

Stores only a SHA-256 hash of each sign-in token and adds replaced_at for token rotation.
Existing tokens are hashed in place, so nobody is logged out.

Revision ID: c41a7e2d9f10
Revises: be5b2cbe13a7
Create Date: 2026-12-01 12:00:00

"""
import hashlib
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c41a7e2d9f10'
down_revision: Union[str, Sequence[str], None] = 'be5b2cbe13a7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    rows = conn.execute(sa.text('SELECT token FROM authtoken')).fetchall()
    for (token,) in rows:
        conn.execute(
            sa.text('UPDATE authtoken SET token = :hashed WHERE token = :token'),
            {'hashed': hashlib.sha256(token.encode()).hexdigest(), 'token': token},
        )
    with op.batch_alter_table('authtoken', schema=None) as batch_op:
        batch_op.alter_column('token', new_column_name='token_hash')
        batch_op.add_column(sa.Column('replaced_at', sa.DateTime(), nullable=True))


def downgrade() -> None:
    # Hashes can't be turned back into tokens: everyone has to log in again
    op.execute('DELETE FROM authtoken')
    with op.batch_alter_table('authtoken', schema=None) as batch_op:
        batch_op.drop_column('replaced_at')
        batch_op.alter_column('token_hash', new_column_name='token')

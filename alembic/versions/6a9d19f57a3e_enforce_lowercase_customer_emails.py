"""enforce lowercase customer emails

Revision ID: 6a9d19f57a3e
Revises: c1e4f461e6f7
Create Date: 2026-12-19 23:57:45.102545

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '6a9d19f57a3e'
down_revision: Union[str, Sequence[str], None] = 'c1e4f461e6f7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_check_constraint(
        "customers_email_lowercase_check",
        "customers",
        "email = lower(email)"
    )


def downgrade() -> None:
    op.drop_constraint(
        "customers_email_lowercase_check",
        "customers",
        type_="check"
    )

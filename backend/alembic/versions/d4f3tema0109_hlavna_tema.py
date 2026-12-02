"""hlavná téma setu (koreň stromu tém Rebrickable)

Revision ID: d4f3tema0109
Revises: c3e2vydanie0108
Create Date: 2026-12-02 12:00:00.000000

Rebrickable dáva setu najužšiu tému (Mining), City je jej koreň. Koreň sa
ukladá do ``catalog_items.theme_root``; staršie riadky ho dostanú na pozadí
(``services/theme_roots.py``), migrácia sieť nepoužíva. Písané ručne.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d4f3tema0109"
down_revision: str | Sequence[str] | None = "c3e2vydanie0108"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("catalog_items", sa.Column("theme_root", sa.String(length=120), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("catalog_items") as batch:
        batch.drop_column("theme_root")

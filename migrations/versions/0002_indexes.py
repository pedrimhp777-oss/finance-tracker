"""Índices de desempenho para as consultas mais comuns.

Revision ID: 0002_indexes
Revisão anterior: 0001_initial
Data: 2026-11-14

Contexto: bancos legados (Neon) têm as tabelas criadas por create_all e não
executam 0001; o caminho correto é `alembic stamp 0001_initial` seguido de
`alembic upgrade head`. Esta migração cria apenas os índices e é aplicada
normalmente nesse upgrade, tanto em banco legado quanto em ambiente novo.

`alembic stamp head` num banco legado pularia esta migração e deixaria os
índices ausentes (um downgrade posterior falharia ao tentar removê-los).

Seguro para PostgreSQL e SQLite (CREATE INDEX puro, sem DDL destrutivo).
"""

from alembic import op
import sqlalchemy as sa


revision = "0002_indexes"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Listagem: filtro por usuário + ordenação por data.
    op.create_index("ix_transactions_user_date", "transactions", ["user_id", "date"])
    # Resumo: soma por tipo de transação de cada usuário.
    op.create_index("ix_transactions_user_type", "transactions", ["user_id", "type"])


def downgrade() -> None:
    op.drop_index("ix_transactions_user_type", table_name="transactions")
    op.drop_index("ix_transactions_user_date", table_name="transactions")

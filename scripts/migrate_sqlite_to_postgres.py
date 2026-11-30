"""Copia usuários e transações de um SQLite existente para um PostgreSQL vazio.

Pré-requisito: o destino já precisa ter o schema criado e versionado pelo
Alembic (`alembic upgrade head`, revisão 0005_user_cascade). O script NÃO cria
tabelas — schema fora do Alembic divergiria silenciosamente de produção.

Defina DATABASE_URL apontando para o PostgreSQL de destino antes de rodar.
O SQLite de origem é somente leitura; nada nele é alterado.
"""

import argparse
import sys
from datetime import timezone
from pathlib import Path

# Rodando como `python scripts/migrate_sqlite_to_postgres.py`, o sys.path[0] é
# `scripts/` e `import app` falharia. A raiz do repositório entra na frente.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import create_engine, func, inspect, select, text

from app.database import engine as target_engine
from app.models import Transaction, User

EXPECTED_REVISION = "0005_user_cascade"


def _require_migrated_target() -> None:
    """Falha cedo se o destino não estiver no head gerenciado pelo Alembic."""
    tables = set(inspect(target_engine).get_table_names())
    missing = {"users", "transactions", "alembic_version"} - tables
    if missing:
        raise SystemExit(
            "PostgreSQL de destino sem o schema do Alembic "
            f"(faltam: {', '.join(sorted(missing))}). "
            "Rode `alembic upgrade head` antes de migrar."
        )

    with target_engine.connect() as conn:
        revision = conn.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar()

    if revision != EXPECTED_REVISION:
        raise SystemExit(
            f"PostgreSQL de destino na revisão {revision!r}; "
            f"esperado {EXPECTED_REVISION!r}. "
            "Rode `alembic upgrade head` antes de migrar."
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "sqlite_file",
        nargs="?",
        default="finance.db",
        help="Path to the current SQLite file (default: ./finance.db)",
    )
    args = parser.parse_args()
    sqlite_file = Path(args.sqlite_file).expanduser().resolve()
    if not sqlite_file.is_file():
        raise SystemExit(f"SQLite database not found: {sqlite_file}")

    _require_migrated_target()
    source_engine = create_engine(f"sqlite:///{sqlite_file.as_posix()}")
    try:
        with source_engine.connect() as source:
            users = [dict(row._mapping) for row in source.execute(select(User.__table__))]
            transactions = [
                dict(row._mapping) for row in source.execute(select(Transaction.__table__))
            ]
        for row in users:
            created_at = row.get("created_at")
            if created_at is not None and created_at.tzinfo is None:
                row["created_at"] = created_at.replace(tzinfo=timezone.utc)
        for row in transactions:
            created_at = row.get("date")
            if created_at is not None and created_at.tzinfo is None:
                row["date"] = created_at.replace(tzinfo=timezone.utc)

        with target_engine.begin() as target:
            existing_users = target.execute(text("SELECT count(*) FROM users")).scalar_one()
            existing_transactions = target.execute(
                text("SELECT count(*) FROM transactions")
            ).scalar_one()
            if existing_users or existing_transactions:
                raise SystemExit(
                    "The PostgreSQL database is not empty. Migration stopped without copying data."
                )

            if users:
                target.execute(User.__table__.insert(), users)
            if transactions:
                target.execute(Transaction.__table__.insert(), transactions)

            for table in (User.__table__, Transaction.__table__):
                max_id = target.execute(select(func.max(table.c.id))).scalar()
                has_rows = (
                    target.execute(select(table.c.id).limit(1)).first() is not None
                )
                target.execute(
                    text(
                        "SELECT setval(pg_get_serial_sequence(:table_name, 'id'), "
                        ":max_id, :has_rows)"
                    ),
                    {
                        "table_name": table.name,
                        "max_id": max_id or 1,
                        "has_rows": has_rows,
                    },
                )

        print(f"Copied {len(users)} users and {len(transactions)} transactions.")
        print("The SQLite source was left unchanged.")
    finally:
        source_engine.dispose()


if __name__ == "__main__":
    main()


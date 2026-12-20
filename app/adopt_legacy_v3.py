"""One-time baseline for the original unversioned V3 database only."""
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from pathlib import Path
from sqlalchemy import inspect, text

from .database import engine


def baseline(connection):
    inspector = inspect(connection)
    tables = set(inspector.get_table_names())
    expected = {
        "customers": {"customer_id", "customer_name", "email", "password_hash",
                      "address", "created_at", "is_active"},
        "products": {"product_id", "product_name", "price", "stock"},
    }
    if tables != set(expected):
        raise RuntimeError("Expected only the two original V3 tables. No changes made.")
    connection.execute(text("LOCK TABLE customers, products IN EXCLUSIVE MODE NOWAIT"))
    for table, names in expected.items():
        columns = inspector.get_columns(table)
        nullable = {c["name"] for c in columns if c["nullable"]}
        primary_key = inspector.get_pk_constraint(table)["constrained_columns"]
        if ({c["name"] for c in columns} != names
                or nullable != ({"address"} if table == "customers" else set())
                or primary_key != [table[:-1] + "_id"]):
            raise RuntimeError(f"Unexpected legacy schema for {table}.")
    if not any(c["column_names"] == ["email"] for c in inspector.get_unique_constraints("customers")):
        raise RuntimeError("Missing unique constraint on customers.email.")
    duplicates = connection.scalar(text(
        "SELECT 1 FROM customers GROUP BY lower(email) HAVING count(*) > 1 LIMIT 1"
    ))
    if duplicates:
        raise RuntimeError("Resolve case-insensitive duplicate emails before upgrading.")
    connection.execute(text("UPDATE customers SET email = lower(email) WHERE email <> lower(email)"))
    context = MigrationContext.configure(connection)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    context.stamp(ScriptDirectory.from_config(config), "859196f9a1b5")


if __name__ == "__main__":
    with engine.begin() as conn:
        baseline(conn)
    print("Legacy V3 baseline recorded. Run python -m alembic upgrade head.")

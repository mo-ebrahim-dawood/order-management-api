"""Create V3 tables once in a fresh PostgreSQL database."""
from sqlalchemy import inspect

from . import models
from .database import Base, engine


def main():
    with engine.begin() as connection:
        existing = set(inspect(connection).get_table_names())
        if existing.intersection({"products", "customers", "orders", "order_items"}):
            raise RuntimeError("Order Manager tables already exist. Use a fresh V3 database.")
        Base.metadata.create_all(connection)


if __name__ == "__main__":
    main()

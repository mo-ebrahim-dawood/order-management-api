"""Exercise V2 in its own temporary schema in the PostgreSQL test database."""
import os
from pathlib import Path
import unittest
from uuid import uuid4

import psycopg2
from psycopg2.extras import RealDictCursor
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url

from app import v2_raw_sql as api


@unittest.skipUnless(os.getenv("V3_TEST_DATABASE_URL"), "Set V3_TEST_DATABASE_URL for PostgreSQL tests")
class OrderTests(unittest.TestCase):
    def setUp(self):
        url = make_url(os.environ["V3_TEST_DATABASE_URL"])
        if url.get_backend_name() != "postgresql" or not (url.database or "").endswith("_test"):
            raise ValueError("Use a dedicated PostgreSQL database ending in _test")
        dsn = url.set(drivername="postgresql").render_as_string(hide_password=False)
        schema = "orders_" + uuid4().hex
        self.conn = psycopg2.connect(dsn, cursor_factory=RealDictCursor)
        self.conn.autocommit = True
        self.addCleanup(self.conn.close)
        with self.conn.cursor() as cursor:
            cursor.execute(f"CREATE SCHEMA {schema}")
            cursor.execute(f"SET search_path TO {schema}")
            self.addCleanup(self.cleanup_schema, schema)
            for script in ("schema.sql", "seed.sql"):
                cursor.execute((Path(__file__).resolve().parents[1] / "sql" / script).read_text())

        def test_session():
            connection = psycopg2.connect(
                dsn, options=f"-c search_path={schema}", cursor_factory=RealDictCursor
            )
            try:
                with connection.cursor() as cursor:
                    yield connection, cursor
            finally:
                connection.close()

        api.app.dependency_overrides[api.get_db] = test_session
        self.addCleanup(api.app.dependency_overrides.pop, api.get_db)
        self.client = TestClient(api.app)
        self.addCleanup(self.client.close)
        self.order = {"customer_id": 1, "products": [{"product_id": 1, "quantity": 2}]}

    def cleanup_schema(self, schema):
        with self.conn.cursor() as cursor:
            cursor.execute(f"DROP SCHEMA {schema} CASCADE")

    def state(self):
        with self.conn.cursor() as cursor:
            cursor.execute("""
                SELECT stock, (SELECT count(*) FROM orders) AS orders,
                       (SELECT count(*) FROM order_items) AS items
                FROM products WHERE product_id = 1
            """)
            return dict(cursor.fetchone())

    def test_stock_restored_after_cancellation(self):
        before = self.state()
        response = self.client.post("/orders", json=self.order)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.state(), {"stock": 8, "orders": 1, "items": 1})
        path = f"/orders/{response.json()['order_id']}"
        self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(self.client.delete(path).status_code, 204)
        self.assertEqual(self.state(), before)

    def test_insufficient_stock_rolls_back_first_item(self):
        before = self.state()
        self.order["products"].append({"product_id": 2, "quantity": 51})
        self.assertEqual(self.client.post("/orders", json=self.order).status_code, 409)
        self.assertEqual(self.state(), before)

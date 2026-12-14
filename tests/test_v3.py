"""Integration tests using a disposable schema in a dedicated PostgreSQL database."""
import os
import secrets
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema


@unittest.skipUnless(os.getenv("V3_TEST_DATABASE_URL"), "Set V3_TEST_DATABASE_URL to run PostgreSQL tests")
class V3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        url = os.environ["V3_TEST_DATABASE_URL"]
        target = make_url(url)
        if target.get_backend_name() != "postgresql" or not (target.database or "").endswith("_test"):
            raise ValueError("Use a PostgreSQL test database ending in _test")
        with patch.dict(os.environ, V3_DATABASE_URL=url):
            from app.database import Base, get_db
            from app.v3_sqlalchemy import app

        cls.app = app
        cls.dependency = staticmethod(get_db)
        schema = "test_" + uuid4().hex
        engine = create_engine(target.set(drivername="postgresql+psycopg2"))
        cls.addClassCleanup(engine.dispose)
        with engine.begin() as conn:
            conn.execute(CreateSchema(schema))

        def cleanup():
            with engine.begin() as conn:
                conn.execute(DropSchema(schema, cascade=True))

        cls.addClassCleanup(cleanup)
        cls.engine = engine.execution_options(schema_translate_map={None: schema})
        Base.metadata.create_all(cls.engine)

    def setUp(self):
        connection = self.engine.connect()
        self.addCleanup(connection.close)
        transaction = connection.begin()
        self.addCleanup(transaction.rollback)
        self.db = Session(connection, join_transaction_mode="create_savepoint")
        self.addCleanup(self.db.close)
        self.app.dependency_overrides[self.dependency] = lambda: self.db
        self.addCleanup(self.app.dependency_overrides.pop, self.dependency)
        self.client = self.enter_client()
        self.product = {"product_name": "Mouse", "price": "19.95", "stock": 3}
        self.customer = {"customer_name": "Demo", "email": "demo@example.com",
                         "address": "Cairo", "password": secrets.token_urlsafe(24)}

    def enter_client(self):
        client = TestClient(self.app)
        self.addCleanup(client.close)
        return client

    def create(self, path, data):
        response = self.client.post(path, json=data)
        self.assertEqual(response.status_code, 201)
        return response.json()

    def test_product_lifecycle(self):
        item = self.create("/products", self.product)
        url = f"/products/{item['product_id']}"
        self.assertEqual(item["price"], "19.95")
        self.assertEqual(self.client.get("/products").json(), [item])
        self.assertEqual(self.client.get(url).json(), item)
        updated = dict(self.product, stock=5)
        self.assertEqual(self.client.put(url, json=updated).json()["stock"], 5)
        self.assertEqual(self.client.patch(url, json={"stock": 0}).json()["stock"], 0)
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_product_route(self):
        paths = self.app.openapi()["paths"]
        self.assertIn("post", paths["/products"])
        self.assertNotIn("/products/products", paths)

    def test_invalid_products(self):
        for change in [{"price": "1.234"}, {"price": 0}, {"price": "100000000.00"},
                       {"stock": -1}, {"product_name": "  "}]:
            with self.subTest(change=change):
                result = self.client.post("/products", json=self.product | change)
                self.assertEqual(result.status_code, 422)

    def test_product_patch(self):
        item = self.create("/products", self.product)
        url = f"/products/{item['product_id']}"
        for data, code in [({}, 400), ({"stock": None}, 422), ({"price": "-1"}, 422)]:
            self.assertEqual(self.client.patch(url, json=data).status_code, code)
        self.assertEqual(self.client.get(url).json(), item)

    def test_customer_password(self):
        from app.models import Customers
        from app.security import verify_password

        item = self.create("/customers", self.customer)
        self.assertNotIn("password", item)
        self.assertNotIn("password_hash", item)
        hashed = self.db.scalar(select(Customers.password_hash))
        self.assertTrue(verify_password(self.customer["password"], hashed))
        self.assertFalse(verify_password("wrong", hashed))

    def test_customer_lifecycle(self):
        item = self.create("/customers", self.customer)
        url = f"/customers/{item['customer_id']}"
        self.assertEqual(self.client.get(url).json(), item)
        self.assertEqual(self.client.get("/customers").json(), [item])
        data = {"customer_name": "Test", "email": "test@example.com", "address": "Giza"}
        self.assertEqual(self.client.put(url, json=data).json()["customer_name"], "Test")
        self.assertIsNone(self.client.patch(url, json={"address": None}).json()["address"])
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.get("/customers").json(), [])

    def test_duplicate_email(self):
        self.create("/customers", self.customer)
        self.assertEqual(self.client.post("/customers", json=self.customer).status_code, 409)
        self.assertEqual(len(self.client.get("/customers").json()), 1)

    def test_customer_patch(self):
        item = self.create("/customers", self.customer)
        url = f"/customers/{item['customer_id']}"
        for data, code in [({}, 400), ({"email": None}, 422), ({"customer_name": " "}, 422)]:
            self.assertEqual(self.client.patch(url, json=data).status_code, code)

    def test_invalid_customers(self):
        for change in [{"email": "invalid"}, {"password": "short"}, {"customer_name": " "}]:
            result = self.client.post("/customers", json=self.customer | change)
            self.assertEqual(result.status_code, 422)

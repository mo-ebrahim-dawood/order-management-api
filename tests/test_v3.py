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
        with patch.dict(os.environ, V3_DATABASE_URL=url, SECRET_KEY=secrets.token_hex(32)):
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

    def request(self, method, path, status, headers=None, **kwargs):
        response = self.client.request(method, path, headers=headers, **kwargs)
        self.assertEqual(response.status_code, status, f"{method} {path}: {response.status_code}")
        if status == 204:
            self.assertEqual(response.content, b"")
        elif status < 300:
            self.assertNotIn("password_hash", response.text)
            return response.json()

    def register(self, **changes):
        return self.request("POST", "/customers", 201, json=self.customer | changes)

    def login(self, email="demo@example.com", status=200, password=None):
        result = self.request("POST", "/login", status, data={
            "username": email, "password": password or self.customer["password"]
        })
        if status == 200:
            self.assertEqual(result["token_type"], "bearer")
            return {"Authorization": "Bearer " + result["access_token"]}

    def admin(self):
        from app.models import Customers
        row = self.register(email="admin@example.com")
        self.db.get(Customers, row["customer_id"]).is_admin = True
        self.db.commit()
        return self.login("admin@example.com")

    def test_routes(self):
        self.request("GET", "/", 200)
        paths = self.app.openapi()["paths"]
        self.assertNotIn("/products/products", paths)
        self.assertIn("post", paths["/products"])
        self.assertIn("/customers/me", paths)

    def test_password_and_duplicate_email(self):
        from app.models import Customers
        from app.security import verify_password
        item = self.register(email="Demo@Example.com")
        self.assertEqual(item["email"], "demo@example.com")
        self.assertNotIn("password", item)
        hashed = self.db.scalar(select(Customers.password_hash))
        self.assertTrue(verify_password(self.customer["password"], hashed))
        self.assertFalse(verify_password("wrong", hashed))
        self.request("POST", "/customers", 409, json=self.customer)
        self.assertEqual(len(self.db.scalars(select(Customers)).all()), 1)

    def test_registration_validation(self):
        for change in ({"password": "short"}, {"email": "bad"}, {"customer_name": " "},
                       {"address": " "}, {"is_admin": True}, {"is_active": False}):
            with self.subTest(fields=list(change)):
                self.request("POST", "/customers", 422, json=self.customer | change)

    def test_login_and_profile(self):
        item = self.register()
        self.login(status=401, password="wrong")
        self.login("unknown@example.com", 401)
        headers = self.login(" DEMO@example.com ")
        self.assertEqual(self.request("GET", "/customers/me", 200, headers), item)

    def test_token_validation(self):
        import jwt
        from app import config
        from time import time
        subject = str(self.register()["customer_id"])
        valid = {"sub": subject, "exp": int(time()) + 300}
        self.request("GET", "/customers/me", 401)
        for claims in ({"sub": subject}, {"exp": valid["exp"]}, valid | {"exp": 1},
                       valid | {"sub": "0"}, valid | {"sub": "unknown"}):
            token = jwt.encode(claims, config.SECRET_KEY, algorithm=config.ALGORITHM)
            self.request("GET", "/customers/me", 401, {"Authorization": "Bearer " + token})

    def test_permissions(self):
        self.register()
        user = self.login()
        profile = {"customer_name": "Test", "address": None}
        for method, path, data in [
            ("GET", "/customers", None), ("GET", "/customers/1", None),
            ("PUT", "/customers/1", profile), ("PATCH", "/customers/1", profile),
            ("DELETE", "/customers/1", None), ("PATCH", "/customers/1/activate", None),
            ("POST", "/products", self.product), ("PUT", "/products/1", self.product),
            ("PATCH", "/products/1", self.product), ("DELETE", "/products/1", None),
            ("PATCH", "/products/1/activate", None)
        ]:
            with self.subTest(method=method, path=path):
                self.request(method, path, 401, json=data)
                self.request(method, path, 403, user, json=data)

    def test_profile_updates(self):
        item = self.register()
        for path, headers in [("/customers/me", self.login()),
                              (f"/customers/{item['customer_id']}", self.admin())]:
            self.request("PUT", path, 422, headers, json={"customer_name": "Amy"})
            self.request("PUT", path, 200, headers, json={"customer_name": "Amy", "address": "Giza"})
            row = self.request("PATCH", path, 200, headers, json={"customer_name": "Jo"})
            self.assertEqual(row["address"], "Giza")
            row = self.request("PATCH", path, 200, headers, json={"address": None})
            self.assertIsNone(row["address"])
            self.request("PATCH", path, 400, headers, json={})
            for change in ({"customer_name": None}, {"is_admin": True}, {"is_active": True},
                           {"email": "other@example.com"}):
                self.request("PATCH", path, 422, headers, json=change)

    def test_customer_deactivation(self):
        item = self.register()
        path = f"/customers/{item['customer_id']}"
        user, admin = self.login(), self.admin()
        me = "/customers/me"
        admin_id = self.request("GET", me, 200, admin)["customer_id"]
        self.request("DELETE", me, 403, admin)
        self.request("DELETE", f"/customers/{admin_id}", 403, admin)
        self.request("DELETE", me, 204, user)
        self.request("GET", me, 401, user)
        self.login(status=401)
        self.request("GET", path, 404, admin)
        self.assertEqual(len(self.request("GET", "/customers", 200, admin)), 1)
        self.request("PATCH", path + "/activate", 200, admin)
        self.assertEqual(self.request("GET", path, 200, admin), item)
        self.request("DELETE", path, 204, admin)
        self.request("DELETE", path, 204, admin)

    def test_product_lifecycle(self):
        admin = self.admin()
        item = self.request("POST", "/products", 201, admin, json=self.product)
        path = f"/products/{item['product_id']}"
        self.assertEqual(item["price"], "19.95")
        self.assertEqual(self.request("GET", "/products", 200), [item])
        self.assertEqual(self.request("GET", path, 200), item)
        updated = self.request("PUT", path, 200, admin, json=self.product | {"stock": 5})
        self.assertEqual(updated["stock"], 5)
        changed = self.request("PATCH", path, 200, admin, json={"stock": 0})
        self.assertEqual(changed["stock"], 0)
        self.request("DELETE", path, 204, admin)
        self.request("DELETE", path, 204, admin)
        self.request("GET", path, 404)
        self.assertEqual(self.request("GET", "/products", 200), [])
        self.request("PATCH", path + "/activate", 200, admin)
        self.assertEqual(self.request("GET", path, 200), changed)

    def test_product_validation(self):
        admin = self.admin()
        for change in ({"price": "1.234"}, {"price": 0}, {"price": "100000000.00"},
                       {"stock": -1}, {"product_name": " "}, {"is_active": False}):
            self.request("POST", "/products", 422, admin, json=self.product | change)
        item = self.request("POST", "/products", 201, admin, json=self.product)
        path = f"/products/{item['product_id']}"
        self.request("PATCH", path, 400, admin, json={})
        for change in ({"stock": None}, {"price": None}, {"stock": -1}, {"product_name": " "}):
            self.request("PATCH", path, 422, admin, json=change)
        self.assertEqual(self.request("GET", path, 200), item)

    def test_missing_records(self):
        admin = self.admin()
        for path in ("/products/99999", "/customers/99999"):
            self.request("GET", path, 404, admin)
            self.request("DELETE", path, 404, admin)
            self.request("PATCH", path + "/activate", 404, admin)

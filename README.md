# Order Management API

A Python backend learning project that explores REST API development in three stages: in-memory storage, PostgreSQL with raw SQL, and SQLAlchemy ORM. The ORM version is still in progress.

| Version | Storage | Current functionality |
| --- | --- | --- |
| V1 | Python list | Order CRUD, Pydantic validation |
| V2 | PostgreSQL / psycopg2 | Order CRUD, multi-product orders, stock updates, transactions and row locking |
| V3 | PostgreSQL / SQLAlchemy | Product listing, ORM model and session dependency |

## Setup

Python 3.10+ and PostgreSQL are required for the database versions. V1 runs without a database.

```bash
python -m venv .venv
```

Activate the environment (PowerShell: `.\.venv\Scripts\Activate.ps1`; macOS/Linux: `source .venv/bin/activate`), then:

```bash
python -m pip install -r requirements.txt
python -m uvicorn app.v1_in_memory:app --reload
```

Open http://127.0.0.1:8000/docs to explore the endpoints. Stop the server before starting another version on the same port.

### PostgreSQL versions

1. Create a **new empty** PostgreSQL database named `fastapi` (or choose another database name). Do not run the schema against an existing database with data.
2. Execute `sql/schema.sql` in the new database using pgAdmin Query Tool or `psql`. Optionally run `sql/seed.sql` once to add synthetic customers and products.
3. Copy `.env.example` to `.env` and replace `CHANGE_ME` with your local database password. If the password contains URL-reserved characters, URL-encode it. Never commit `.env`.
4. Start the raw SQL version or the ORM version:

```bash
python -m uvicorn app.v2_raw_sql:app --reload
# Or, after stopping V2:
python -m uvicorn app.v3_sqlalchemy:app --reload
```

The schema was reconstructed from the original queries and ORM model, not exported from the original database. It adds a date default, cascading deletion of order items, numeric price constraints and foreign-key indexes. These are setup choices for a new database.

## API example (V2)

`POST /orders` with a customer and products from the seed data:

```json
{"customer_id": 1, "products": [{"product_id": 1, "quantity": 2}]}
```

V1 and V2 support GET, POST, PUT, PATCH and DELETE on orders (collection or individual routes as appropriate). V3 exposes `GET /products` and a root endpoint only. V2 updates stock and orders within the same transaction, using parameterized SQL and `FOR UPDATE` locks. Each request gets its own connection and cursor in this prepared version.

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

The checked-in tests cover V1 only. V2/V3 still need PostgreSQL integration tests and verification against a running database. No deployment, authentication or production readiness is claimed. V1 uses random IDs and in-memory storage; V2 opens one connection per request rather than using a pool. V3 is a work in progress.

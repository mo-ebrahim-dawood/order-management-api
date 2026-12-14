# Order Management API

I started with an in-memory orders API, then added PostgreSQL transactions for orders and stock. In V3 I'm using SQLAlchemy to build the product and customer endpoints. Orders still run in V2.

| Version | Entry point | What you can try |
| --- | --- | --- |
| V1 | `app.v1_in_memory:app` | Order CRUD in a Python list. Data resets on restart. |
| V2 | `app.v2_raw_sql:app` | Multi-product orders, stock updates, row locks and rollback using psycopg2. |
| V3 | `app.v3_sqlalchemy:app` | Product and customer CRUD, Pydantic responses, password hashing and customer deactivation. |

**Use separate databases for V2 and V3.** Their customer tables have different columns. The SQL files in `sql/` are for V2 only. No migration is needed to keep using V2.

## Local setup

Use Python 3.10+ and run commands from the repository root. For Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

On macOS/Linux activate with `source .venv/bin/activate`. Open [Swagger UI](http://127.0.0.1:8000/docs) after starting any version. Stop the server before switching versions on the same port.

For V2 or V3, install PostgreSQL and copy `.env.example` to `.env` **only if you have no existing .env**. Otherwise add the missing variable to your file. Replace CHANGE_ME locally and URL-encode reserved characters in credentials. Keep .env private. Use synthetic data only.

## V3 — products and customers

1. Create a new, empty PostgreSQL database named `fastapi_v3` in pgAdmin or with `createdb fastapi_v3`.
2. Point `V3_DATABASE_URL` to it. Use a different database name from V2's `DATABASE_URL`.
3. Run the first command once to create the tables. On later starts, run only the second command.

```powershell
python -m app.init_v3
python -m uvicorn app.v3_sqlalchemy:app --reload
```

The initializer refuses to overwrite existing Order Manager tables. It does not migrate existing data. Starting V3 does not create or change the schema.

| Resource | GET and POST | GET, PUT, PATCH and DELETE |
| --- | --- | --- |
| Products | `/products` | `/products/{id}` |
| Customers | `/customers` | `/customers/{id}` |

Try `POST /products` in Swagger UI:

```json
{"product_name": "Mouse", "price": "19.95", "stock": 3}
```

Prices use Decimal with up to two fractional digits and are returned as strings. Stock cannot be negative. Names are trimmed and cannot be blank.

Customer creation requires a name, email and password of 12–255 characters. Address is optional. Duplicate emails return 409. Responses omit passwords and hashes. PATCH accepts a null address to clear it. DELETE hides a customer from reads, but PUT and PATCH can still update inactive customers and PATCH can reactivate them. Product deletion is permanent.

V3 is for local development. There is no login or access control. Order relationships, stock transactions in the ORM and migrations are still pending.

## V2 — orders with raw SQL

Use `DATABASE_URL` for V2. For a fresh setup, create an empty database named `fastapi`, run `sql/schema.sql` and optionally `sql/seed.sql` once in that database using pgAdmin or psql. Skip these steps for an existing V2 installation. The schema was reconstructed from the queries for local development.

```powershell
python -m uvicorn app.v2_raw_sql:app --reload
```

Try `POST /orders` after loading the sample data:

```json
{"customer_id": 1, "products": [{"product_id": 1, "quantity": 2}]}
```

V2 uses parameterized queries and SELECT FOR UPDATE. Creating an order and deducting stock share a transaction. Each request opens its own connection.

## V1 — in-memory orders

```powershell
python -m uvicorn app.v1_in_memory:app --reload
```

No database required. This early version uses random IDs that can collide.

## Tests

```powershell
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

Without a test URL, only the two V1 tests run. To include the nine V3 integration tests, create a separate PostgreSQL database named `fastapi_v3_test` with permission to create schemas. Set the variable in your shell before running discovery:

```powershell
$env:V3_TEST_DATABASE_URL = "postgresql://postgres:CHANGE_ME@localhost:5432/fastapi_v3_test"
python -m unittest discover -s tests -v
```

Use a local test credential in place of CHANGE_ME. The test database name must end in `_test`. The suite creates a unique schema, rolls back each test and removes that schema at the end. It covers CRUD, validation, duplicate email, hashing and response privacy. V2 has no automated suite yet.

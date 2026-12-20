# Order Management API

I built this project in three stages, starting with a Python list and moving to PostgreSQL. Each stage has its own FastAPI entry point. Use **V3** to try login and role-based access, or **V2** to place a multi-item order and see how inventory changes.

| Version | Storage | What works |
| --- | --- | --- |
| [V3](app/v3_sqlalchemy.py) | PostgreSQL, SQLAlchemy, Alembic | Customer profiles, JWT login, admin permissions, products, deactivation and reactivation |
| [V2](app/v2_raw_sql.py) | PostgreSQL, psycopg2 | Orders, stock checks, row locks, rollback and cancellation |
| [V1](app/v1_in_memory.py) | Python list | Order CRUD and request validation. Restarting resets the data. |

V3 has tables for orders and order items. The order endpoints are still in V2.

## Local setup

Use Python 3.10+ and run these commands from the repository root. The examples use Windows PowerShell. On Linux or macOS activate the environment with `source .venv/bin/activate`.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

V1 can run immediately. For V2 or V3, install PostgreSQL and copy the template only if you have no existing local configuration.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
python -c "import secrets; print(secrets.token_hex(32))"
```

Put the generated key in `SECRET_KEY` in your private `.env` for V3. Keep an existing strong key to preserve valid sessions. Replace the example database credentials locally and URL-encode special characters in passwords. Keep secrets out of Git.

**Keep V2 and V3 in separate databases.** If your standalone V3 project used `DATABASE_URL`, move that value to `V3_DATABASE_URL` before running any commands. Reserve `DATABASE_URL` for V2 or leave it unset. Check shell variables too, since they take precedence over the file.

| Variable | Used by | Example database |
| --- | --- | --- |
| `V3_DATABASE_URL` | V3 and Alembic | fastapi_v3 |
| `DATABASE_URL` | V2 | fastapi |
| `V3_TEST_DATABASE_URL` | PostgreSQL tests only | fastapi_v3_test |

## V3 quick start

Create an empty database named `fastapi_v3` in pgAdmin and point `V3_DATABASE_URL` at it. If you have an older database, check the upgrade instructions below first.

```powershell
python -m alembic upgrade head
python -m uvicorn app.v3_sqlalchemy:app --reload
```

The original `python -m app.init_v3` command now runs Alembic migrations. Starting the API alone leaves the schema unchanged.

### Try a request

1. Open [Swagger UI](http://127.0.0.1:8000/docs) and use `POST /customers` with the synthetic example below.
2. Click **Authorize**. Use the email as the username and enter the password. The form submits to `POST /login`.
3. Call `GET /customers/me`. The response excludes the password hash. Access tokens last 30 minutes.
4. Send `{"customer_name":"Sam"}` to `PATCH /customers/me` to change just the name. PUT requires both name and address. An explicit null clears the address.

```json
{
  "customer_name": "Demo Customer",
  "email": "demo@example.com",
  "password": "local-demo-only-2026",
  "address": "Cairo"
}
```

Use synthetic data for local testing. Registration lowercases emails and rejects duplicates with 409. Passwords must contain 12–255 characters.

| Access | Operations |
| --- | --- |
| Public | Register, log in, list active products, read one product |
| Signed-in customer | Read, replace, edit or deactivate their own profile at `/customers/me` |
| Admin | List and manage customers by ID, create and manage products, reactivate records |

To try admin routes, register a **second** local test account with email `admin@example.com`. In the V3 database, run the following as the database owner, then sign in as that account.

```sql
UPDATE customers SET is_admin = TRUE WHERE email = 'admin@example.com';
```

DELETE deactivates a record. Admins can use `PATCH /customers/{id}/activate` or `PATCH /products/{id}/activate` to restore it. Admin accounts cannot be deactivated through the API. Product prices must be positive with at most two decimal places. Stock can be zero.

### Upgrading an existing V3 database

- **Already tracked by Alembic** — check `python -m alembic current`, back up the database and run `python -m alembic upgrade head`. Check for mixed-case emails before the lowercase constraint is added.
- **Original two-table V3 created by the old init command** — stop writes, back up the database and try the steps below on a copy. Use this only for the original customers and products schema without an Alembic history. Never use it for V2 or a custom schema.

```powershell
python -m app.adopt_legacy_v3
python -m alembic upgrade head
python -m alembic check
```

The one-time helper checks the table layout, lowercases existing emails and records the first revision. It stops if two emails would become identical. Resolve those records manually before retrying. The baseline commits separately. If a later migration fails, inspect the error and current revision before retrying the upgrade. Avoid downgrading a populated database because earlier revisions drop tables.

## Earlier versions

For V2, create a separate database named `fastapi`. Run [schema.sql](sql/schema.sql) and optionally [seed.sql](sql/seed.sql) once in that empty database. Start the API with:

```powershell
python -m uvicorn app.v2_raw_sql:app --reload
```

With the sample data, try `POST /orders`:

```json
{"customer_id": 1, "products": [{"product_id": 1, "quantity": 2}]}
```

V2 locks each product row before checking stock. If the next product is unavailable, the transaction rolls back the order and the earlier stock deduction. Cancelling an order restores its stock.

For V1, stop the previous server and run:

```powershell
python -m uvicorn app.v1_in_memory:app --reload
```

V1 generates random IDs that can collide. Both earlier versions are local demos without authentication.

## Tests

Install the development dependencies. In PostgreSQL create a **dedicated** database ending in `_test` with permission to create schemas. Set the test URL in the shell, replacing the sample credentials.

```powershell
python -m pip install -r requirements-dev.txt
$env:V3_TEST_DATABASE_URL = "postgresql://postgres:CHANGE_ME@localhost:5432/fastapi_v3_test"
python -m unittest discover -s tests -v
```

The suite runs two in-memory tests, two raw SQL tests and eleven ORM tests. V2 and V3 create separate temporary schemas and clean them up. Without the test variable, only V1 runs. Check the summary for skipped tests.

- [V1](tests/test_in_memory.py) exercises the order lifecycle and quantity validation.
- [V2](tests/test_v2.py) checks inventory restoration and rollback after a failed second item.
- [V3](tests/test_v3.py) checks login, token validation, permissions, password hashing, profile updates, product operations and soft deletion.

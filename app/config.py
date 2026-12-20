import os

from dotenv import load_dotenv
from sqlalchemy.engine import make_url

load_dotenv()


def get_v3_url():
    value = os.getenv("V3_DATABASE_URL")
    if not value:
        raise RuntimeError("Set V3_DATABASE_URL for V3. DATABASE_URL belongs to V2.")
    target = make_url(value)
    if target.get_backend_name() != "postgresql" or not target.database:
        raise RuntimeError("V3 requires a named PostgreSQL database.")
    legacy = os.getenv("DATABASE_URL")
    if legacy and make_url(legacy).database == target.database:
        raise RuntimeError("Use separate database names for V2 and V3.")
    return target.set(drivername="postgresql+psycopg2").render_as_string(hide_password=False)


DATABASE_URL = get_v3_url()
SECRET_KEY = os.getenv("SECRET_KEY", "")
if len(SECRET_KEY.strip().encode()) < 32:
    raise RuntimeError("Set SECRET_KEY to a randomly generated value of at least 32 bytes.")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

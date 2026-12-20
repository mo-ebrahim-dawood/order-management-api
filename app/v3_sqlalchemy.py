from fastapi import FastAPI
from .routers import products, customers, auth
from .logging_config import configure_logging


configure_logging()

app = FastAPI(
    title="Order Manager API",
    version="1.0.0"
)

app.include_router(customers.router)
app.include_router(auth.router)
app.include_router(products.router)

@app.get("/", tags=["General"])
def root():
    return {"message": "Welcome to Order Manager"}

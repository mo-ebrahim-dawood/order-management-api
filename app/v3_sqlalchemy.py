from fastapi import FastAPI
from .routers import products, customers


app = FastAPI(
    title="Order Manager API",
    version="1.0.0"
)

app.include_router(products.router)
app.include_router(customers.router)


@app.get("/", tags=["General"])
def root():
    return {"message": "Hello to Order Manager"}

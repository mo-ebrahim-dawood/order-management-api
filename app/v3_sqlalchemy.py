from fastapi import FastAPI, Depends
from sqlalchemy.orm import Session
from sqlalchemy import select

from . import models
from .database import SessionLocal

app = FastAPI()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/")
def root():
    return {"message": "Hello World"}


@app.get("/products")
def get_products(db: Session = Depends(get_db)):
    products = db.scalars(select(models.Product)).all()
    return products

from fastapi import APIRouter, HTTPException, Response, Depends
from sqlalchemy.orm import Session
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from .. import models, schemas
from ..database import  get_db


router = APIRouter(
    prefix="/products",
    tags=["Products"]
)


@router.get("", response_model=list[schemas.ProductResponse])
def get_products(db: Session = Depends(get_db)):
    products = db.scalars(
        select(models.Products)
    ).all()

    return products


@router.get("/{id}", response_model=schemas.ProductResponse)
def get_product_id(id: int,db: Session = Depends(get_db)):

    product = db.get(models.Products, id)

    if not product:
        raise HTTPException(
            status_code=404,
            detail= "product not found."
        )

    return product


@router.post(
        "",
        status_code=201,
        response_model=schemas.ProductResponse
        )
def create_product(product: schemas.ProductItem, db: Session = Depends(get_db)):
    try:
        new_product = models.Products(**product.model_dump())

        db.add(new_product)
        db.commit()
        db.refresh(new_product)

        return new_product

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal database error."
        )


@router.delete("/{id}", status_code=204)
def delete_product(id: int, db: Session = Depends(get_db)):
    try:
        product = db.get(models.Products, id)

        if product is None:
            raise HTTPException(
                status_code=404,
                detail="Product not found."
            )

        db.delete(product)
        db.commit()

        return Response(status_code=204)

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal database error."
        )


@router.put("/{id}", response_model=schemas.ProductResponse)
def update_product(
    id: int,
    new_product: schemas.ProductItem,
    db: Session = Depends(get_db)
    ):

    try:
        product = db.get(models.Products, id)

        if product is None:
            raise HTTPException(
                status_code=404,
                detail="Product not found."
            )

        product.product_name = new_product.product_name
        product.price = new_product.price
        product.stock = new_product.stock

        db.commit()
        db.refresh(product)

        return product

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal database error."
        )


@router.patch("/{id}", response_model=schemas.ProductResponse)
def patch_product(
    id: int,
    new_product: schemas.ProductUpdate,
    db: Session = Depends(get_db)
):
    try:
        product = db.get(models.Products, id)

        if product is None:
            raise HTTPException(
                status_code=404,
                detail="Product not found."
            )

        updated_data = new_product.model_dump(exclude_unset=True)

        if not updated_data:
            raise HTTPException(
                status_code=400,
                detail="No fields provided to update."
            )

        if any(value is None for value in updated_data.values()):
            raise HTTPException(
                status_code=422,
                detail="Fields cannot be null."
            )

        for key, value in updated_data.items():
            setattr(product, key, value)

        db.commit()

        return product

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal database error."
        )

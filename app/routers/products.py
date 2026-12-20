from fastapi import APIRouter, HTTPException, Response, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from .. import database, models, schemas
from ..exceptions import handle_database_error
from ..permissions import require_admin


router = APIRouter(prefix="/products",tags=["Products"])


def get_active_product(id: int, db: Session):
    product = db.get(models.Products, id)

    if product is None or not product.is_active:
        raise HTTPException(status_code=404, detail="Product not found.")

    return product


@router.get("", response_model=list[schemas.ProductResponse])
def get_products(db: Session = Depends(database.get_db)):
    try:
        products = db.scalars(
            select(models.Products)
            .where(models.Products.is_active.is_(True))
            .order_by(models.Products.product_id)
        ).all()

        return products

    except SQLAlchemyError as error:
        handle_database_error(db, error)


@router.get("/{id}", response_model=schemas.ProductResponse)
def get_product_id(id: int, db: Session = Depends(database.get_db)):
    try:
        return get_active_product(id, db)

    except SQLAlchemyError as error:
        handle_database_error(db, error)


@router.post(
    "",
    status_code=201,
    response_model=schemas.ProductResponse
)
def create_product(
    product: schemas.ProductCreate,
    db: Session = Depends(database.get_db),
    admin: models.Products = Depends(require_admin)
):
    try:
        new_product = models.Products(**product.model_dump())

        db.add(new_product)
        db.commit()
        db.refresh(new_product)

        return new_product

    except SQLAlchemyError as error:
        handle_database_error(db, error)


@router.put("/{id}", response_model=schemas.ProductResponse)
def update_product(
    id: int,
    new_product: schemas.ProductCreate,
    db: Session = Depends(database.get_db),
    admin: models.Products = Depends(require_admin)
):
    try:
        product = get_active_product(id, db)

        product.product_name = new_product.product_name
        product.price = new_product.price
        product.stock = new_product.stock

        db.commit()
        db.refresh(product)

        return product

    except SQLAlchemyError as error:
        handle_database_error(db, error)


@router.patch("/{id}", response_model=schemas.ProductResponse)
def patch_product(
    id: int,
    new_product: schemas.ProductUpdate,
    db: Session = Depends(database.get_db),
    admin: models.Products = Depends(require_admin)
):
    try:
        product = get_active_product(id, db)
        updated_data = new_product.model_dump(exclude_unset=True)

        if not updated_data:
            raise HTTPException(
                status_code=400,
                detail="No fields provided to update."
            )

        if any(value is None for value in updated_data.values()):
            raise HTTPException(status_code=422, detail="Fields cannot be null.")


        for key, value in updated_data.items():
            setattr(product, key, value)

        db.commit()
        db.refresh(product)

        return product

    except SQLAlchemyError as error:
        handle_database_error(db, error)


@router.delete("/{id}", status_code=204)
def delete_product(
    id: int,
    db: Session = Depends(database.get_db),
    admin: models.Products = Depends(require_admin)
):
    try:
        product = db.get(models.Products, id)

        if product is None:
            raise HTTPException(status_code=404, detail="Product not found.")


        if not product.is_active:
            return Response(status_code=204)

        product.is_active = False
        db.commit()

        return Response(status_code=204)

    except SQLAlchemyError as error:
        handle_database_error(db, error)


@router.patch("/{id}/activate", response_model=schemas.ProductResponse)
def activate_product(
    id: int,
    db: Session = Depends(database.get_db),
    admin: models.Customers = Depends(require_admin)
):
    try:
        product = db.get(models.Products, id)

        if product is None:
            raise HTTPException(status_code=404, detail="Product not found.")

        if not product.is_active:
            product.is_active = True

            db.commit()
            db.refresh(product)

        return product

    except SQLAlchemyError as error:
         handle_database_error(db, error)

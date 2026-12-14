from fastapi import APIRouter, HTTPException, Response, Depends
from sqlalchemy.orm import Session
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
from .. import models, schemas
from ..database import get_db
from ..security import hash_password


router = APIRouter(
    prefix=("/customers"),
    tags=["Customers"]
)


@router.get("", response_model=list[schemas.CustomerResponse])
def get_customers(db: Session = Depends(get_db)):
    customers = db.scalars(
        select(models.Customers).where(
            models.Customers.is_active.is_(True)
        )
    ).all()

    return customers


@router.get("/{id}", response_model=schemas.CustomerResponse)
def get_customer(id: int, db: Session = Depends(get_db)):
    customer = db.get(models.Customers, id)

    if customer is None or not customer.is_active:
        raise HTTPException(
            status_code=404,
            detail="Customer not found."
        )

    return customer


@router.post(
    "",
    status_code=201,
    response_model=schemas.CustomerResponse
)
def create_customer(
    customer: schemas.CustomerCreate,
    db: Session = Depends(get_db)
):
    try:
        customer_data = customer.model_dump(exclude={"password"})

        new_customer = models.Customers(
            **customer_data,
            password_hash=hash_password(customer.password)
        )

        db.add(new_customer)
        db.commit()
        db.refresh(new_customer)

        return new_customer

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Customer data conflicts with database constraints."
        )

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal database error."
        )


@router.put("/{id}", response_model=schemas.CustomerResponse)
def update_customer(
    id: int,
    new_customer: schemas.CustomerBase,
    db: Session = Depends(get_db)
    ):
    try:
        customer = db.get(models.Customers, id)

        if customer is None:
            raise HTTPException(
                status_code=404,
                detail="Customer not found."
            )

        customer.customer_name = new_customer.customer_name
        customer.email = new_customer.email
        customer.address = new_customer.address

        db.commit()
        db.refresh(customer)

        return customer

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Customer data conflicts with database constraints."
        )
    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal database error."
        )


@router.patch("/{id}", response_model=schemas.CustomerResponse)
def patch_customer(
    id: int,
    new_customer: schemas.CustomerUpdate,
    db: Session = Depends(get_db)
    ):
    try:
        customer = db.get(models.Customers, id)

        if customer is None:
            raise HTTPException(
                status_code=404,
                detail="Customer not found."
            )

        updated_data = new_customer.model_dump(exclude_unset=True)

        if not updated_data:
            raise HTTPException(
                status_code=400,
                detail="No fields provided to update."
            )

        if any(
            value is None
            for key, value in updated_data.items()
            if key != "address"
        ):
            raise HTTPException(
                status_code=422,
                detail="Required fields cannot be null."
            )

        for key, value in updated_data.items():
            setattr(customer, key, value)

        db.commit()
        db.refresh(customer)

        return customer

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Customer data conflicts with database constraints."
        )
    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal database error."
        )


@router.delete("/{id}", status_code=204)
def delete_customers(id: int, db: Session = Depends(get_db)):
    try:
        customer = db.get(models.Customers, id)

        if customer is None:
            raise HTTPException(
                status_code=404,
                detail="Customer not found."
            )

        customer.is_active = False
        db.commit()

        return Response(status_code=204)

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal database error."
        )

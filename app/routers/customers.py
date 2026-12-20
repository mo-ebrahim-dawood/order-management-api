from fastapi import APIRouter, HTTPException, Response, Depends
from sqlalchemy.orm import Session
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError, IntegrityError

from .. import database, models, schemas, security, tokens
from ..exceptions import handle_database_error, handle_integrity_error
from ..permissions import require_admin

router = APIRouter(prefix="/customers", tags=["Customers"])


def get_active_customer(id: int, db: Session):
    customer = db.get(models.Customers, id)
    if customer is None or not customer.is_active:
        raise HTTPException(status_code=404, detail="Customer not found.")
    return customer


def deactivate_customer(customer: models.Customers, db: Session):
    if customer.is_admin:
        raise HTTPException(
            status_code=403,
            detail="Admin accounts cannot be deactivated here."
        )

    if customer.is_active:
        customer.is_active = False
        db.commit()

    return Response(status_code=204)


def update_profile(
    customer: models.Customers,
    new_customer: schemas.CustomerReplace | schemas.CustomerUpdate,
    db: Session
):
    data = new_customer.model_dump(exclude_unset=True)

    if not data:
        raise HTTPException(
            status_code=400,
            detail="No fields provided to update."
        )

    if "customer_name" in data:
        if data["customer_name"] is None:
            raise HTTPException(
                status_code=422,
                detail="Customer name cannot be null."
            )

        customer.customer_name = data["customer_name"]

    if "address" in data:
        customer.address = data["address"]

    db.commit()
    db.refresh(customer)

    return customer


@router.post("", status_code=201, response_model=schemas.CustomerResponse)
def create_customer(
    customer: schemas.CustomerCreate, db: Session = Depends(database.get_db)
):
    try:
        customer_data = customer.model_dump(exclude={"password"})

        customer_data["email"] = customer.email.lower()
        customer_data["customer_name"] = customer.customer_name.strip()
        if not customer_data["customer_name"]:
            raise HTTPException(
                status_code=422, detail="Customer name cannot be blank."
            )
        if customer.address is not None:
            customer_data["address"] = customer.address.strip()
            if not customer_data["address"]:
                raise HTTPException(status_code=422, detail="Address cannot be blank.")

        new_customer = models.Customers(
            **customer_data, password_hash=security.hash_password(customer.password)
        )

        db.add(new_customer)
        db.commit()
        db.refresh(new_customer)

        return new_customer

    except IntegrityError as error:
        handle_integrity_error(db, error)

    except SQLAlchemyError as error:
        handle_database_error(db, error)


@router.get("/me", response_model=schemas.CustomerResponse)
def get_me(
    current_customer: models.Customers = Depends(tokens.get_current_user)
):
    return current_customer


@router.put("/me", response_model=schemas.CustomerResponse)
def update_me(
    new_customer: schemas.CustomerReplace,
    db: Session = Depends(database.get_db),
    current_customer: models.Customers = Depends(tokens.get_current_user)
):
    try:
        return update_profile(current_customer, new_customer, db)

    except IntegrityError as error:
        handle_integrity_error(db, error)
    except SQLAlchemyError as error:
        handle_database_error(db, error)


@router.patch("/me", response_model=schemas.CustomerResponse)
def patch_me(
    new_customer: schemas.CustomerUpdate,
    db: Session = Depends(database.get_db),
    current_customer: models.Customers = Depends(tokens.get_current_user)
):
    try:
        return update_profile(current_customer, new_customer, db)

    except IntegrityError as error:
        handle_integrity_error(db, error)
    except SQLAlchemyError as error:
        handle_database_error(db, error)


@router.delete("/me", status_code=204)
def delete_me(
    db: Session = Depends(database.get_db),
    current_customer: models.Customers = Depends(tokens.get_current_user)
):
    try:
        return deactivate_customer(current_customer, db)

    except SQLAlchemyError as error:
        handle_database_error(db, error)


@router.get("", response_model=list[schemas.CustomerResponse])
def get_customers(
    db: Session = Depends(database.get_db),
    admin: models.Customers = Depends(require_admin)
):
    try:
        return db.scalars(
            select(models.Customers)
            .where(models.Customers.is_active.is_(True))
            .order_by(models.Customers.customer_id)
        ).all()
    except SQLAlchemyError as error:
        handle_database_error(db, error)


@router.get("/{id}", response_model=schemas.CustomerResponse)
def get_customer(
    id: int,
    db: Session = Depends(database.get_db),
    admin: models.Customers = Depends(require_admin)
):
    try:
        return get_active_customer(id, db)
    except SQLAlchemyError as error:
        handle_database_error(db, error)


@router.put("/{id}", response_model=schemas.CustomerResponse)
def update_customer(
    id: int,
    new_customer: schemas.CustomerReplace,
    db: Session = Depends(database.get_db),
    admin: models.Customers = Depends(require_admin)
):
    try:
        customer = get_active_customer(id, db)

        return update_profile(customer, new_customer, db)

    except IntegrityError as error:
        handle_integrity_error(db, error)
    except SQLAlchemyError as error:
        handle_database_error(db, error)


@router.patch("/{id}", response_model=schemas.CustomerResponse)
def patch_customer(
    id: int,
    new_customer: schemas.CustomerUpdate,
    db: Session = Depends(database.get_db),
    admin: models.Customers = Depends(require_admin)
):
    try:
        customer = get_active_customer(id, db)

        return update_profile(customer, new_customer, db)

    except IntegrityError as error:
        handle_integrity_error(db, error)
    except SQLAlchemyError as error:
        handle_database_error(db, error)


@router.delete("/{id}", status_code=204)
def delete_customer(
    id: int,
    db: Session = Depends(database.get_db),
    admin: models.Customers = Depends(require_admin)
):
    try:
        customer = db.get(models.Customers, id)

        if customer is None:
            raise HTTPException(status_code=404, detail="Customer not found.")

        return deactivate_customer(customer, db)
    except SQLAlchemyError as error:
        handle_database_error(db, error)


@router.patch("/{id}/activate", response_model=schemas.CustomerResponse)
def activate_customer(
    id: int,
    db: Session = Depends(database.get_db),
    admin: models.Customers = Depends(require_admin)
):
    try:
        customer = db.get(models.Customers, id)

        if customer is None:
            raise HTTPException(status_code=404,detail="Customer not found.")

        if not customer.is_active:
            customer.is_active = True

            db.commit()
            db.refresh(customer)

        return customer

    except SQLAlchemyError as error:
        handle_database_error(db, error)

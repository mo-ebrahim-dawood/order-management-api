from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .. import database, models, schemas, security, tokens
from ..exceptions import handle_database_error


router = APIRouter(tags=["Authentication"])

DUMMY_HASH = security.hash_password("unused-login-placeholder")


@router.post("/login", response_model=schemas.Token)
def login(
    customer_credentials: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(database.get_db)
):
    email = customer_credentials.username.strip().lower()

    try:
        customer = db.scalar(
            select(models.Customers).where(models.Customers.email == email)
        )
    except SQLAlchemyError as error:
        handle_database_error(db, error)

    password_hash = customer.password_hash if customer is not None else DUMMY_HASH
    valid_password = security.verify_password(
        customer_credentials.password, password_hash
    )

    if customer is None or not valid_password or not customer.is_active:
        raise HTTPException(
            status_code=401,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"}
        )

    access_token = tokens.create_access_token(
        data={"sub": str(customer.customer_id)}
    )

    return {"access_token": access_token, "token_type": "bearer"}

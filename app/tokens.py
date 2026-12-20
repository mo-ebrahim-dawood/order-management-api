from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from . import config, database, models, schemas
from .exceptions import handle_database_error


oauth2_schema = OAuth2PasswordBearer(tokenUrl="login")


def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    to_encode["exp"] = datetime.now(timezone.utc) + timedelta(
        minutes=config.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    return jwt.encode(to_encode, config.SECRET_KEY, algorithm=config.ALGORITHM)


def verify_access_token(
    token: str, credentials_exception: HTTPException
) -> schemas.TokenData:
    try:
        payload = jwt.decode(
            token,
            config.SECRET_KEY,
            algorithms=[config.ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
        subject = payload["sub"]
        customer_id = int(subject)
    except (InvalidTokenError, ValueError, TypeError, OverflowError):
        raise credentials_exception

    if customer_id <= 0:
        raise credentials_exception

    return schemas.TokenData(customer_id=customer_id)


def get_current_user(
    token: str = Depends(oauth2_schema),
    db: Session = Depends(database.get_db),
) -> models.Customers:
    credentials_exception = HTTPException(
        status_code=401,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    token_data = verify_access_token(token, credentials_exception)

    try:
        customer = db.get(models.Customers, token_data.customer_id)
    except SQLAlchemyError as error:
        handle_database_error(db, error)

    if customer is None or not customer.is_active:
        raise credentials_exception

    return customer

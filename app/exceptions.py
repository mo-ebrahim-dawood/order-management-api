import logging
from fastapi import HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

logger = logging.getLogger(__name__)


def handle_database_error(db: Session, error: SQLAlchemyError):
    db.rollback()

    logger.error(
        "Database operation failed: %s",
        type(error).__name__
    )

    raise HTTPException(
        status_code=500,
        detail="Internal database error."
    )


def handle_integrity_error(db: Session, error: IntegrityError):
    if error.orig.pgcode == "23505":
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="A record with this value already exists."
        )

    handle_database_error(db, error)

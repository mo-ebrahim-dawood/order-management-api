from fastapi import Depends, HTTPException
from . import models, tokens


def require_admin(
    current_customer: models.Customers = Depends(tokens.get_current_user)
):
    if not current_customer.is_admin:
        raise HTTPException(
            status_code=403,
            detail="Admin access required."
        )

    return current_customer

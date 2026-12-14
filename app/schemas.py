from decimal import Decimal
from typing import Annotated
from pydantic import StringConstraints, BaseModel, ConfigDict, Field, EmailStr
from datetime import datetime


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


# Product Schemas

class ProductBase(BaseModel):
    product_name: Name
    price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    stock: int = Field(ge=0)


class ProductItem(ProductBase):
    pass


class ProductUpdate(BaseModel):
    product_name: Name | None = None
    price: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    stock: int | None = Field(default=None, ge=0)


class ProductResponse(ProductBase):
    product_id: int

    model_config = ConfigDict(from_attributes=True)


# Customer Schemas

class CustomerBase(BaseModel):
    customer_name: Name
    email: EmailStr = Field(max_length=255)
    address: str | None = Field(default=None, min_length=1)


class CustomerCreate(CustomerBase):
    password: str = Field(min_length=12, max_length=255)


class CustomerUpdate(BaseModel):
    customer_name: Name | None = None
    email: EmailStr | None = Field(default=None, max_length=255)
    address: str | None = Field(default=None, min_length=1)
    is_active: bool | None = None


class CustomerResponse(CustomerBase):
    customer_id: int
    created_at: datetime
    is_active: bool

    model_config = ConfigDict(from_attributes=True)

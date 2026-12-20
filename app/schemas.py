from pydantic import BaseModel, ConfigDict, Field, EmailStr
from datetime import datetime
from decimal import Decimal


# Customer Schemas

class CustomerBase(BaseModel):
    customer_name: str = Field(min_length=1, max_length=100)
    email: EmailStr = Field(max_length=255)
    address: str | None = Field(default=None, min_length=1)


class CustomerCreate(CustomerBase):
    model_config = ConfigDict(extra="forbid")

    password: str = Field(min_length=12, max_length=255)


class CustomerReplace(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    customer_name: str = Field(min_length=1, max_length=100)
    address: str | None = Field(min_length=1)


class CustomerUpdate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    customer_name: str | None = Field(
        default=None, min_length=1, max_length=100
    )
    address: str | None = Field(default=None, min_length=1)


class CustomerResponse(CustomerBase):
    customer_id: int
    created_at: datetime
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


# Login Schemas

class CustomerLogin(BaseModel):
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=1, max_length=255)


class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    customer_id: int


# Product Schemas

class ProductBase(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    product_name: str = Field(min_length=1, max_length=100)
    price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    stock: int = Field(ge=0)


class ProductCreate(ProductBase):
    model_config = ConfigDict(extra="forbid")


class ProductUpdate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    product_name: str | None = Field(
        default=None, min_length=1, max_length=100
    )
    price: Decimal | None = Field(
        default=None, gt=0, max_digits=10, decimal_places=2
    )
    stock: int | None = Field(default=None, ge=0)


class ProductResponse(ProductBase):
    product_id: int
    created_at: datetime
    is_active: bool

    model_config = ConfigDict(from_attributes=True)

import uuid

from pydantic import BaseModel, Field


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str | None
    name: str | None
    default_currency: str


class UserUpdate(BaseModel):
    # ISO 4217 code of a currency in the currencies table, such as PHP
    default_currency: str = Field(min_length=3, max_length=3)

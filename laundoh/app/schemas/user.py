import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    model_validator,
)

from app.schemas.validators import field_validator

LowercaseEmail = Annotated[EmailStr, AfterValidator(str.lower)]


class UserSchema(BaseModel):
    email: LowercaseEmail
    password: str = Field(..., min_length=8, max_length=128)

    @model_validator(mode="before")
    def validate_fields(cls, values):
        required_fields = ["email", "password"]
        return field_validator(required_fields, values)


class LoginSchema(BaseModel):
    email: LowercaseEmail
    password: str = Field(..., max_length=128)

    @model_validator(mode="before")
    def validate_fields(cls, values):
        required_fields = ["email", "password"]
        return field_validator(required_fields, values)


class RegisterResponse(BaseModel):
    id: uuid.UUID
    email: EmailStr


class TokenResponse(BaseModel):
    token: str
    expiry: datetime


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    address: str | None
    date_of_birth: date | None
    profile_picture_url: str | None


class TenantCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: Annotated[str, AfterValidator(str.lower)] = Field(
        ..., min_length=1, max_length=200
    )
    slug: str = Field(
        ..., min_length=2, max_length=63, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$"
    )
    type: Literal["default", "standard"] = "standard"


class TenantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    type: str
    created_by_id: uuid.UUID
    created_at: datetime


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    role: str
    is_superadmin: bool
    tenant: TenantOut | None
    profile: ProfileOut


class ProfileResponse(BaseModel):
    data: UserOut

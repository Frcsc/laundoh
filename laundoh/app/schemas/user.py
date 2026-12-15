from typing import Annotated

from pydantic import AfterValidator, BaseModel, EmailStr, Field, model_validator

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

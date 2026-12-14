from pydantic import BaseModel, EmailStr, Field, model_validator

from app.schemas.validators import field_validator


class UserSchema(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)

    @model_validator(mode="before")
    def validate_fields(cls, values):
        required_fields = ["email", "password"]
        return field_validator(required_fields, values)


class LoginSchema(BaseModel):
    email: EmailStr
    password: str = Field(..., max_length=128)

    @model_validator(mode="before")
    def validate_fields(cls, values):
        required_fields = ["email", "password"]
        return field_validator(required_fields, values)

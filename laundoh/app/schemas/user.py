from typing import List

from pydantic import BaseModel, model_validator

from app.schemas.validators import field_validator

class UserSchema(BaseModel):
    username: str
    email: str
    password: str

    @model_validator(mode="before")
    def validate_fields(cls, values):
        required_fields = ["username", "email", "password"]
        return field_validator(required_fields, values)
from pydantic import BaseModel, ConfigDict, EmailStr, field_validator
from datetime import datetime


class UserBase(BaseModel):
    name: str
    email: EmailStr
    role: str = "Staff"
    is_active: bool = True


class UserCreate(UserBase):
    password: str


class UserUpdate(BaseModel):
    name: str | None = None
    role: str | None = None
    is_active: bool | None = None


class UserOut(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    last_logged_in_at: datetime | None = None

    @field_validator("role", mode="before")
    @classmethod
    def role_to_str(cls, v):
        if hasattr(v, "name"):
            return v.name
        return v

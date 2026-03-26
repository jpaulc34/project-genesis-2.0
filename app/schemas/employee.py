from pydantic import BaseModel, ConfigDict, EmailStr
from datetime import datetime

class EmployeeBase(BaseModel):
    name: str
    email: EmailStr
    position: str
    address: str | None = None
    contact: str | None = None

class EmployeeCreate(EmployeeBase):
    pass

class EmployeeUpdate(BaseModel):
    name: str | None = None
    position: str | None = None
    address: str | None = None
    contact: str | None = None

class EmployeeOut(EmployeeBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime | None = None

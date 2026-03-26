from pydantic import BaseModel, ConfigDict


class CustomerBase(BaseModel):
    name: str
    customer_type: str = "retail"  # "retail" | "mechanic"
    discount_percent: float | None = None  # override for mechanics; null = use default


class CustomerCreate(CustomerBase):
    pass


class CustomerUpdate(BaseModel):
    name: str | None = None
    customer_type: str | None = None
    discount_percent: float | None = None


class CustomerOut(CustomerBase):
    model_config = ConfigDict(from_attributes=True)

    id: int

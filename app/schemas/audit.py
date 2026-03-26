from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AuditEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None
    user_email: str
    action: str
    resource: str
    resource_id: int | None
    details: str | None
    request_id: str | None
    created_at: datetime

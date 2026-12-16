import uuid
from datetime import datetime

from pydantic import BaseModel


class SessionResponse(BaseModel):
    session_id: str
    user_id: uuid.UUID
    expires_at: datetime

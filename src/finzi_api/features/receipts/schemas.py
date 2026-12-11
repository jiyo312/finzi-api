from pydantic import BaseModel


class ReceiptResponse(BaseModel):
    id: str
    key: str
    filename: str
    content_type: str
    size: int

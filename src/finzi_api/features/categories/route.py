from typing import Annotated

from fastapi import APIRouter, Depends

from .dependencies import get_category_read_service
from .schemas import CategoryResponse
from .service import CategoryService

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[CategoryResponse])
def list_categories(
    service: Annotated[CategoryService, Depends(get_category_read_service)],
) -> list[CategoryResponse]:
    # Every category, sorted by name
    return service.list_all()

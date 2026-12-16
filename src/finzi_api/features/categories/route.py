import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from finzi_api.core.authentication.dependencies import get_current_user_id

from .dependencies import get_category_read_service
from .schemas import CategoryCreate, CategoryResponse, CategoryUpdate
from .service import CategoryService

router = APIRouter(prefix="/categories", tags=["categories"])

# Managing categories needs no categorizer, so none of these routes need an OpenAI key
Service = Annotated[CategoryService, Depends(get_category_read_service)]
UserId = Annotated[uuid.UUID, Depends(get_current_user_id)]


@router.get("", response_model=list[CategoryResponse])
def list_categories(service: Service, user_id: UserId) -> list[CategoryResponse]:
    # The user's categories, sorted by name
    return service.list_all(user_id)


@router.post("", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
def create_category(
    body: CategoryCreate, service: Service, user_id: UserId
) -> CategoryResponse:
    # 409 if the user already has a category with that name
    return service.create(user_id, body)


@router.put("/{category_id}", response_model=CategoryResponse)
def update_category(
    category_id: uuid.UUID, body: CategoryUpdate, service: Service, user_id: UserId
) -> CategoryResponse:
    # Replaces the name, type and description; 404 if not the user's category
    return service.update(user_id, category_id, body)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(category_id: uuid.UUID, service: Service, user_id: UserId) -> None:
    # 409 if transactions still use the category
    service.delete(user_id, category_id)

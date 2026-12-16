import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from finzi_api.core.authentication.dependencies import get_current_user_id

from .dependencies import get_user_service
from .schemas import UserResponse, UserUpdate
from .service import UserService

router = APIRouter(prefix="/me", tags=["users"])


@router.get("", response_model=UserResponse)
def get_me(
    service: Annotated[UserService, Depends(get_user_service)],
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
) -> UserResponse:
    # The signed-in user's id, name and email; 401 without a valid session
    return service.get(user_id)


@router.patch("", response_model=UserResponse)
def update_me(
    body: UserUpdate,
    service: Annotated[UserService, Depends(get_user_service)],
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
) -> UserResponse:
    # Changes the signed-in user's default currency; 400 if it isn't an available currency
    return service.update(user_id, body)

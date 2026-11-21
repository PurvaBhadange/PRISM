"""
PRISM Administrator User Management Endpoints
Enforces admin-only privileges for user provisioning, role assignments, and account resets.
"""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status

from backend.app.api.dependencies import get_auth_service, require_role
from backend.app.schemas import AdminCreateUserRequest, AdminUpdateUserRequest, UserResponse
from backend.app.services.auth_service import AuthService

admin_router = APIRouter(prefix="/api/admin", tags=["Administration"])


@admin_router.get("/users", response_model=List[UserResponse])
def list_users(
    user: dict = Depends(require_role("admin")),
    auth_service: AuthService = Depends(get_auth_service),
) -> List[UserResponse]:
    """Lists all registered system users (admin only)."""
    users = auth_service.list_users()
    return [UserResponse(**u) for u in users]


@admin_router.post("/users", response_model=UserResponse)
def create_user(
    body: AdminCreateUserRequest,
    user: dict = Depends(require_role("admin")),
    auth_service: AuthService = Depends(get_auth_service),
) -> UserResponse:
    """Provisions a new system user with designated role (admin only)."""
    try:
        new_user = auth_service.create_user(
            username=body.username,
            password=body.password,
            role=body.role,
            must_change_password=body.must_change_password,
        )
        return UserResponse(**new_user)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        )


@admin_router.patch("/users/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    body: AdminUpdateUserRequest,
    user: dict = Depends(require_role("admin")),
    auth_service: AuthService = Depends(get_auth_service),
) -> UserResponse:
    """Updates role, active status, or resets password for a user (admin only)."""
    try:
        updated = auth_service.update_user(
            user_id=user_id,
            role=body.role,
            is_active=body.is_active,
            reset_password=body.reset_password,
        )
        return UserResponse(**updated)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        )

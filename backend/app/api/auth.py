"""
PRISM Authentication Endpoints
Handles user login, session generation, credential management, and CSRF token distribution.
"""

from __future__ import annotations

import os
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from backend.app.api.dependencies import get_auth_service, get_current_user, require_role
from backend.app.schemas import ChangePasswordRequest, LoginRequest, LoginResponse, UserResponse
from backend.app.services.auth_service import AuthService

auth_router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@auth_router.post("/login", response_model=LoginResponse)
def login(
    request: Request,
    response: Response,
    body: LoginRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> LoginResponse:
    """Authenticates user credentials and issues a secure HttpOnly session cookie."""
    client_ip = request.client.host if request.client else "127.0.0.1"
    user, err_msg, status_code = auth_service.authenticate(
        username=body.username,
        password=body.password,
        ip_address=client_ip,
    )
    if not user:
        raise HTTPException(
            status_code=status_code or status.HTTP_401_UNAUTHORIZED,
            detail=err_msg or "Invalid username or password.",
        )

    # Issue server-side session
    raw_token, csrf_token = auth_service.create_session(user["id"])

    # Configure secure session cookie
    secure_cookie = os.getenv("PRISM_COOKIE_SECURE", "0").strip() == "1"
    response.set_cookie(
        key="prism_session",
        value=raw_token,
        httponly=True,
        samesite="strict",
        path="/",
        secure=secure_cookie,
        max_age=8 * 3600,
    )

    return LoginResponse(
        user=UserResponse(**user),
        csrf_token=csrf_token,
    )


@auth_router.post("/logout")
def logout(
    request: Request,
    response: Response,
    auth_service: AuthService = Depends(get_auth_service),
) -> dict:
    """Terminates the active session and clears the session cookie."""
    token = request.cookies.get("prism_session")
    if token:
        auth_service.terminate_session(token)

    response.delete_cookie(
        key="prism_session",
        path="/",
        httponly=True,
        samesite="strict",
    )
    return {"status": "logged_out"}


@auth_router.get("/me", response_model=LoginResponse)
def get_current_session_info(
    request: Request,
    user: dict = Depends(get_current_user),
) -> LoginResponse:
    """Returns current user profile and session CSRF token."""
    csrf_token = getattr(request.state, "csrf_token", "")
    return LoginResponse(
        user=UserResponse(**user),
        csrf_token=csrf_token,
    )


@auth_router.post("/change-password", response_model=LoginResponse)
def change_password(
    request: Request,
    response: Response,
    body: ChangePasswordRequest,
    user: dict = Depends(require_role("viewer")),
    auth_service: AuthService = Depends(get_auth_service),
) -> LoginResponse:
    """Changes user password, verifies policy, and invalidates other sessions."""
    success, err_msg = auth_service.change_password(
        user_id=user["id"],
        current_password=body.current_password,
        new_password=body.new_password,
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=err_msg or "Failed to change password.",
        )

    # Issue fresh session
    raw_token, csrf_token = auth_service.create_session(user["id"])
    secure_cookie = os.getenv("PRISM_COOKIE_SECURE", "0").strip() == "1"
    response.set_cookie(
        key="prism_session",
        value=raw_token,
        httponly=True,
        samesite="strict",
        path="/",
        secure=secure_cookie,
        max_age=8 * 3600,
    )

    user_updated = dict(user)
    user_updated["must_change_password"] = False
    return LoginResponse(
        user=UserResponse(**user_updated),
        csrf_token=csrf_token,
    )

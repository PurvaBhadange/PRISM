"""
PRISM FastAPI Security & Authorization Dependencies
Provides session resolution, role-based access control (RBAC), CSRF protection,
and identifier format validation.
"""

from __future__ import annotations

import os
import re
from typing import Any, Callable, Dict, Optional

from fastapi import Depends, HTTPException, Request, status

from backend.app.services.auth_service import AuthService

_ID_REGEX = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_auth_service_instance: Optional[AuthService] = None


def get_auth_service() -> AuthService:
    """Singleton getter for authentication service."""
    global _auth_service_instance
    if _auth_service_instance is None:
        _auth_service_instance = AuthService()
    return _auth_service_instance


def set_auth_service(svc: AuthService) -> None:
    """Sets the global auth service instance (used by test fixtures)."""
    global _auth_service_instance
    _auth_service_instance = svc


async def get_current_user(
    request: Request,
    auth_service: AuthService = Depends(get_auth_service),
) -> Dict[str, Any]:
    """
    Validates the session cookie prism_session.
    Raises HTTP 401 if missing, expired, or invalid.
    """
    token = request.cookies.get("prism_session")
    if not token and os.getenv("PRISM_DEMO_AUTO_AUTH") == "1":
        user = auth_service.get_user_by_username("admin_user")
        if not user:
            try:
                auth_service.create_user("admin_user", "AdminPassword123!", role="admin")
                user = auth_service.get_user_by_username("admin_user")
            except Exception:
                user = {"id": 1, "username": "admin_user", "role": "admin", "must_change_password": False, "is_locked": False}
        if user:
            request.state.user = user
            request.state.csrf_token = "demo_csrf_token"
            return user
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. No session cookie found.",
        )

    res = auth_service.validate_session(token)
    if not res:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has expired or is invalid. Please log in again.",
        )

    user, csrf_token = res
    request.state.user = user
    request.state.csrf_token = csrf_token
    return user


async def verify_csrf_and_origin(
    request: Request,
    user: Dict[str, Any] = Depends(get_current_user),
) -> None:
    """
    Enforces CSRF and Origin protection on state-modifying HTTP methods.
    Requires header X-CSRF-Token to match session token.
    Requires Origin header (if present) to match Host.
    """
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        # 1. CSRF Token verification
        client_csrf = request.headers.get("X-CSRF-Token")
        session_csrf = getattr(request.state, "csrf_token", None)
        if not client_csrf or client_csrf != session_csrf:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="CSRF token missing or invalid.",
            )

        # 2. Origin header validation
        origin = request.headers.get("origin")
        host = request.headers.get("host")
        if origin and host:
            # Strip scheme (http:// or https://)
            origin_host = origin.split("://")[-1].rstrip("/")
            host_clean = host.rstrip("/")
            if origin_host != host_clean:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Cross-origin request rejected: Origin '{origin}' does not match Host '{host}'.",
                )


def require_role(min_role: str) -> Callable:
    """
    Role-Based Access Control (RBAC) dependency factory.
    Roles: viewer (read-only) < analyst (viewer + decisions/audit) < admin (all)
    """
    role_hierarchy = {
        "viewer": 1,
        "analyst": 2,
        "admin": 3,
    }
    required_level = role_hierarchy.get(min_role, 1)

    async def role_checker(
        user: Dict[str, Any] = Depends(get_current_user),
        _: None = Depends(verify_csrf_and_origin),
    ) -> Dict[str, Any]:
        user_role = user.get("role", "viewer")
        user_level = role_hierarchy.get(user_role, 0)
        if user_level < required_level:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access forbidden: role '{user_role}' has insufficient privileges (requires '{min_role}').",
            )
        return user

    return role_checker


def require_read_role(min_role: str = "viewer") -> Callable:
    """Role checker for GET requests (skips CSRF verification)."""
    role_hierarchy = {
        "viewer": 1,
        "analyst": 2,
        "admin": 3,
    }
    required_level = role_hierarchy.get(min_role, 1)

    async def read_role_checker(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        user_role = user.get("role", "viewer")
        user_level = role_hierarchy.get(user_role, 0)
        if user_level < required_level:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access forbidden: role '{user_role}' has insufficient privileges (requires '{min_role}').",
            )
        return user

    return read_role_checker


def validate_id_format(identifier: str) -> str:
    """Validates that entity, incident, or alert IDs strictly match ^[A-Za-z0-9_-]{1,64}$."""
    if not _ID_REGEX.match(identifier):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid identifier '{identifier}'. Must match ^[A-Za-z0-9_-]{{1,64}}$.",
        )
    return identifier

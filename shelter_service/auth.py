import os
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

JWT_SECRET = os.getenv(
    "JWT_SECRET",
    "super-secret-key-up-distributed-systems-2026",
)
JWT_ALGORITHM = "HS256"
security = HTTPBearer(auto_error=False)

ROLE_ALIASES = {
    "ADMIN": "ADMIN",
    "SHELTER": "SHELTER_MANAGER",
    "SHELTER_MANAGER": "SHELTER_MANAGER",
    "ORGANIZATION": "ORG_MANAGER",
    "ORG_MANAGER": "ORG_MANAGER",
}


def normalize_role(role: str | None) -> str | None:
    if not role:
        return None
    return ROLE_ALIASES.get(str(role).strip().upper())


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
):
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer token is required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = jwt.decode(
            credentials.credentials,
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sub", "role", "exp"]},
        )
        raw_user_id = payload.get("sub") or payload.get("user_id")
        role = normalize_role(payload.get("role"))
        if raw_user_id is None or role is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload",
                headers={"WWW-Authenticate": "Bearer"},
            )

        return {
            "user_id": int(raw_user_id),
            "role": role,
            "shelter_id": (
                int(payload["shelter_id"])
                if payload.get("shelter_id") is not None
                else None
            ),
            "organization_id": (
                int(payload["organization_id"])
                if payload.get("organization_id") is not None
                else None
            ),
        }
    except HTTPException:
        raise
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except (jwt.PyJWTError, TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
            headers={"WWW-Authenticate": "Bearer"},
        )


def require_roles(*roles):
    allowed = {normalize_role(r) for r in roles}

    def role_checker(current_user: dict = Depends(get_current_user)):
        if normalize_role(current_user.get("role")) not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource",
            )
        return current_user

    return role_checker


def check_shelter_ownership(
    shelter_id: int,
    current_user: dict = Depends(get_current_user),
):
    role = normalize_role(current_user.get("role"))
    if role == "ADMIN":
        return True
    if role != "SHELTER_MANAGER":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this shelter",
        )
    if current_user.get("shelter_id") != shelter_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this shelter",
        )
    return True
import os

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

# Keep this value identical to Auth Service while the team is using its
# current development configuration. In deployment, set JWT_SECRET through
# environment variables in both services.
JWT_SECRET = os.getenv(
    "JWT_SECRET",
    "super-secret-key-up-distributed-systems-2026",
)
JWT_ALGORITHM = "HS256"

bearer = HTTPBearer(auto_error=False)

ROLE_ALIASES = {
    "ADMIN": "ADMIN",
    "SHELTER": "SHELTER_MANAGER",
    "SHELTER_MANAGER": "SHELTER_MANAGER",
    "ORGANIZATION": "ORG_MANAGER",
    "ORG_MANAGER": "ORG_MANAGER",
}


class CurrentUser(BaseModel):
    user_id: int
    role: str
    shelter_id: int | None = None
    organization_id: int | None = None


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> CurrentUser:
    if credentials is None:
        raise HTTPException(
            status_code=401,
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
        raw_role = str(payload.get("role", "")).upper()
        role = ROLE_ALIASES.get(raw_role)
        if role is None:
            raise HTTPException(status_code=403, detail="This user role is not allowed")

        return CurrentUser(
            user_id=int(payload["sub"]),
            role=role,
            shelter_id=(
                int(payload["shelter_id"])
                if payload.get("shelter_id") is not None
                else None
            ),
            organization_id=(
                int(payload["organization_id"])
                if payload.get("organization_id") is not None
                else None
            ),
        )
    except HTTPException:
        raise
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

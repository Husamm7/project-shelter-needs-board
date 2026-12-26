import os
import time
import hashlib
import jwt
from typing import Optional
from fastapi import FastAPI, Depends, HTTPException, status, Security
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from database.database import get_db
from auth_service.models import User


class UserRegisterSchema(BaseModel):
    username: str = Field(..., example="ahmad_user")
    email: EmailStr = Field(..., example="ahmad@example.com")
    password: str = Field(..., min_length=6, example="Secret123!")
    role: str = Field(..., example="ADMIN")
    shelter_id: Optional[int] = None
    organization_id: Optional[int] = None


class UserLoginSchema(BaseModel):
    username: str = Field(..., example="ahmad_user")
    password: str = Field(..., example="Secret123!")


class UserResponseSchema(BaseModel):
    user_id: int
    username: str
    email: str
    role: str
    shelter_id: Optional[int] = None
    organization_id: Optional[int] = None
    is_active: bool

    class Config:
        from_attributes = True


class TokenResponseSchema(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    username: str


JWT_SECRET = os.getenv(
    "JWT_SECRET",
    "super-secret-key-up-distributed-systems-2026",
)
JWT_ALGORITHM = "HS256"
JWT_EXPIRES_IN = 3600

security = HTTPBearer()

app = FastAPI(
    title="Auth Service",
    description="Authentication microservice integrated with PostgreSQL/SQLAlchemy ORM.",
    version="1.0.0"
)


def hash_password(password: str) -> str:
    salt = "up_gaza_dist_sys_salt"
    return hashlib.sha256((password + salt).encode('utf-8')).hexdigest()


def create_jwt_token(user: User) -> str:
    payload = {
        "sub": str(user.user_id),
        "username": user.username,
        "role": user.role,
        "shelter_id": user.shelter_id,
        "organization_id": user.organization_id,
        "exp": int(time.time()) + JWT_EXPIRES_IN
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


@app.post(
    "/auth/register",
    response_model=UserResponseSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user"
)
def register(payload: UserRegisterSchema, db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(
        (User.username == payload.username) | (User.email == payload.email)
    ).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username or email is already registered."
        )

    if payload.role not in ["ADMIN", "SHELTER", "ORGANIZATION"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid role. Allowed roles are: ADMIN, SHELTER, ORGANIZATION."
        )

    new_user = User(
        username=payload.username,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        shelter_id=payload.shelter_id,
        organization_id=payload.organization_id,
        is_active=True
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


@app.post(
    "/auth/login",
    response_model=TokenResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="User login"
)
def login(payload: UserLoginSchema, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username).first()

    if not user or user.password_hash != hash_password(payload.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password."
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated."
        )

    token = create_jwt_token(user)
    return TokenResponseSchema(
        access_token=token,
        token_type="bearer",
        role=user.role,
        username=user.username
    )


@app.get(
    "/auth/me",
    response_model=UserResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Get current user profile"
)
def get_me(credentials: HTTPAuthorizationCredentials = Security(security), db: Session = Depends(get_db)):
    token = credentials.credentials
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = int(payload.get("sub"))

        user = db.query(User).filter(User.user_id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User account not found."
            )
        return user
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired."
        )
    except (jwt.PyJWTError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token."
        )

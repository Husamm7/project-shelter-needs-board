from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import BigInteger, Column, DateTime, String, func

from database.database import Base


class Organization(Base):
    __tablename__ = "organizations"

    organization_id = Column(BigInteger, primary_key=True)
    name = Column(String(150), nullable=False, unique=True)
    contact_email = Column(String(255), nullable=False, unique=True)
    phone = Column(String(30))
    created_at = Column(DateTime, server_default=func.now())


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    contact_email: EmailStr
    phone: str | None = Field(default=None, max_length=30)


class OrganizationOut(OrganizationCreate):
    model_config = ConfigDict(from_attributes=True)

    organization_id: int

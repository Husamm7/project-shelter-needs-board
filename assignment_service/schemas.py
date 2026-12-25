from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class AssignmentCreate(BaseModel):
    need_id: int = Field(gt=0)
    # ADMIN may supply an organization_id. Organization users are always
    # restricted to the organization_id inside their JWT.
    organization_id: int | None = Field(default=None, gt=0)


class AssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    assignment_id: int
    need_id: int
    organization_id: int
    status: str
    assigned: datetime | None = None
    updated_at: datetime | None = None


class DeliveryCreate(BaseModel):
    quantity: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


class DeliveryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    delivery_id: int
    assignment_id: int
    quantity: Decimal
    delivery_date: datetime | None = None


class DeliveryResult(BaseModel):
    delivery_id: int
    assignment_id: int
    quantity: Decimal
    delivery_date: datetime | None
    assignment_status: str
    total_delivered: Decimal
    remaining_quantity: Decimal

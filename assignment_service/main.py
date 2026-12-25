import hashlib
import json
import logging
import os
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database.database import get_db
from assignment_service.auth import CurrentUser, get_current_user
from assignment_service.models import (
    Assignment,
    Delivery,
    IdempotencyRecord,
    Need,
    Organization,
    OutboxEvent,
)
from assignment_service.outbox_worker import run_outbox_worker
from assignment_service.schemas import (
    AssignmentCreate,
    AssignmentOut,
    DeliveryCreate,
    DeliveryOut,
    DeliveryResult,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    worker_thread = None
    enabled = os.getenv("ASSIGNMENT_OUTBOX_WORKER_ENABLED", "true").lower()

    if enabled in ("1", "true", "yes"):
        _worker_stop.clear()
        worker_thread = threading.Thread(
            target=run_outbox_worker,
            args=(_worker_stop,),
            name="assignment-outbox-worker",
            daemon=True,
        )
        worker_thread.start()

    try:
        yield
    finally:
        _worker_stop.set()
        if worker_thread and worker_thread.is_alive():
            worker_thread.join(timeout=2)


app = FastAPI(
    title="Assignment Service",
    description="Assigns organizations to shelter needs and tracks deliveries.",
    version="1.0.0",
    lifespan=lifespan,
)

ACTIVE_STATUSES = ("ASSIGNED", "IN_PROGRESS")
ALL_STATUSES = (
    "PENDING",
    "ASSIGNED",
    "IN_PROGRESS",
    "FULFILLED",
    "CANCELLED",
    "REJECTED",
)

_worker_stop = threading.Event()


def enqueue_event(db: Session, event_name: str, **data) -> None:
    payload = {
        "event": event_name,
        **data,
        "occurred_at": datetime.now(timezone.utc).isoformat(),
    }
    db.add(
        OutboxEvent(
            event_type=event_name,
            payload=payload,
        )
    )


def resolve_organization_id(user: CurrentUser, requested_id: int | None) -> int:
    if user.role == "ADMIN":
        if requested_id is None:
            raise HTTPException(
                status_code=422,
                detail="organization_id is required for ADMIN requests",
            )
        return requested_id

    if user.role != "ORG_MANAGER":
        raise HTTPException(
            status_code=403,
            detail="Only an organization manager can request an assignment",
        )

    if user.organization_id is None:
        raise HTTPException(
            status_code=403,
            detail="The token is not linked to an organization",
        )

    if requested_id is not None and requested_id != user.organization_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot request an assignment for another organization",
        )

    return user.organization_id


def require_shelter_manager(user: CurrentUser, need: Need) -> None:
    if user.role == "ADMIN":
        return

    if user.role != "SHELTER_MANAGER":
        raise HTTPException(
            status_code=403,
            detail="Only the shelter manager can approve or reject this request",
        )

    if user.shelter_id is None or user.shelter_id != need.shelter_id:
        raise HTTPException(
            status_code=403,
            detail="This shelter does not belong to the current user",
        )


def require_organization_owner(user: CurrentUser, organization_id: int) -> None:
    if user.role == "ADMIN":
        return

    if user.role != "ORG_MANAGER":
        raise HTTPException(
            status_code=403,
            detail="Only the organization manager can perform this action",
        )

    if user.organization_id is None or user.organization_id != organization_id:
        raise HTTPException(
            status_code=403,
            detail="This assignment does not belong to your organization",
        )


def get_assignment_for_user(
    db: Session,
    assignment_id: int,
    user: CurrentUser,
) -> Assignment:
    assignment = (
        db.query(Assignment)
        .filter(Assignment.assignment_id == assignment_id)
        .first()
    )
    if assignment is None:
        raise HTTPException(status_code=404, detail="Assignment not found")

    if user.role == "ADMIN":
        return assignment

    if user.role == "ORG_MANAGER":
        if assignment.organization_id != user.organization_id:
            raise HTTPException(status_code=403, detail="Access denied")
        return assignment

    if user.role == "SHELTER_MANAGER":
        need = db.query(Need).filter(Need.need_id == assignment.need_id).first()
        if need is None or need.shelter_id != user.shelter_id:
            raise HTTPException(status_code=403, detail="Access denied")
        return assignment

    raise HTTPException(status_code=403, detail="Access denied")


def assignment_response(assignment: Assignment) -> dict:
    return AssignmentOut.model_validate(assignment).model_dump(mode="json")


@app.get("/health")
def health():
    return {"service": "assignment-service", "status": "healthy"}


@app.post("/assignments", response_model=AssignmentOut, status_code=201)
def create_assignment_request(
    payload: AssignmentCreate,
    idempotency_key: str = Header(
        ...,
        alias="Idempotency-Key",
        min_length=8,
        max_length=128,
    ),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """An organization requests a need; the shelter manager approves it later."""
    organization_id = resolve_organization_id(user, payload.organization_id)

    request_data = {
        "need_id": payload.need_id,
        "organization_id": organization_id,
    }
    request_hash = hashlib.sha256(
        json.dumps(request_data, sort_keys=True).encode("utf-8")
    ).hexdigest()

    existing_key = (
        db.query(IdempotencyRecord)
        .filter(
            IdempotencyRecord.user_id == user.user_id,
            IdempotencyRecord.idempotency_key == idempotency_key,
        )
        .first()
    )
    if existing_key is not None:
        if existing_key.request_hash != request_hash:
            raise HTTPException(
                status_code=409,
                detail="This Idempotency-Key was already used with different data",
            )
        existing_assignment = (
            db.query(Assignment)
            .filter(Assignment.assignment_id == existing_key.assignment_id)
            .first()
        )
        if existing_assignment is None:
            raise HTTPException(status_code=500, detail="Idempotency record is incomplete")
        return JSONResponse(
            status_code=200,
            content=jsonable_encoder(assignment_response(existing_assignment)),
        )

    need = db.query(Need).filter(Need.need_id == payload.need_id).first()
    if need is None:
        raise HTTPException(status_code=404, detail="Need not found")

    if need.status != "OPEN":
        raise HTTPException(
            status_code=409,
            detail="This need is not open for new assignment requests",
        )

    organization = (
        db.query(Organization)
        .filter(Organization.organization_id == organization_id)
        .first()
    )
    if organization is None:
        raise HTTPException(status_code=404, detail="Organization not found")

    active_assignment = (
        db.query(Assignment)
        .filter(
            Assignment.need_id == payload.need_id,
            Assignment.status.in_((*ACTIVE_STATUSES, "FULFILLED")),
        )
        .first()
    )
    if active_assignment is not None:
        raise HTTPException(
            status_code=409,
            detail="This need already has an active assignment",
        )

    assignment = Assignment(
        need_id=payload.need_id,
        organization_id=organization_id,
        status="PENDING",
    )

    try:
        db.add(assignment)
        db.flush()

        db.add(
            IdempotencyRecord(
                user_id=user.user_id,
                idempotency_key=idempotency_key,
                request_hash=request_hash,
                assignment_id=assignment.assignment_id,
            )
        )
        db.commit()
        db.refresh(assignment)
        return assignment

    except IntegrityError:
        db.rollback()

        # A simultaneous retry with the same key may have won the unique constraint.
        existing_key = (
            db.query(IdempotencyRecord)
            .filter(
                IdempotencyRecord.user_id == user.user_id,
                IdempotencyRecord.idempotency_key == idempotency_key,
            )
            .first()
        )
        if existing_key is not None:
            if existing_key.request_hash != request_hash:
                raise HTTPException(
                    status_code=409,
                    detail="This Idempotency-Key was already used with different data",
                )
            existing_assignment = (
                db.query(Assignment)
                .filter(Assignment.assignment_id == existing_key.assignment_id)
                .first()
            )
            if existing_assignment is not None:
                return JSONResponse(
                    status_code=200,
                    content=jsonable_encoder(assignment_response(existing_assignment)),
                )

        raise HTTPException(
            status_code=409,
            detail="The request conflicts with an existing database record",
        )


@app.get("/assignments", response_model=list[AssignmentOut])
def list_assignments(
    status_filter: str | None = Query(default=None, alias="status"),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Assignment)

    if user.role == "ADMIN":
        pass
    elif user.role == "ORG_MANAGER":
        if user.organization_id is None:
            raise HTTPException(status_code=403, detail="Token has no organization_id")
        query = query.filter(Assignment.organization_id == user.organization_id)
    elif user.role == "SHELTER_MANAGER":
        if user.shelter_id is None:
            raise HTTPException(status_code=403, detail="Token has no shelter_id")
        query = query.join(Need, Need.need_id == Assignment.need_id).filter(
            Need.shelter_id == user.shelter_id
        )
    else:
        raise HTTPException(status_code=403, detail="Access denied")

    if status_filter is not None:
        normalized_status = status_filter.upper()
        if normalized_status not in ALL_STATUSES:
            raise HTTPException(status_code=422, detail="Invalid assignment status")
        query = query.filter(Assignment.status == normalized_status)

    return query.order_by(Assignment.assignment_id.desc()).all()


@app.get("/assignments/{assignment_id}", response_model=AssignmentOut)
def get_assignment(
    assignment_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_assignment_for_user(db, assignment_id, user)


@app.post("/assignments/{assignment_id}/approve", response_model=AssignmentOut)
def approve_assignment(
    assignment_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assignment = (
        db.query(Assignment)
        .filter(Assignment.assignment_id == assignment_id)
        .with_for_update()
        .first()
    )
    if assignment is None:
        raise HTTPException(status_code=404, detail="Assignment not found")

    need = (
        db.query(Need)
        .filter(Need.need_id == assignment.need_id)
        .with_for_update()
        .first()
    )
    if need is None:
        raise HTTPException(status_code=404, detail="Need not found")

    require_shelter_manager(user, need)

    if assignment.status != "PENDING":
        raise HTTPException(status_code=409, detail="Only pending requests can be approved")

    if need.status != "OPEN":
        raise HTTPException(status_code=409, detail="The need is no longer open")

    active_assignment = (
        db.query(Assignment)
        .filter(
            Assignment.need_id == need.need_id,
            Assignment.status.in_((*ACTIVE_STATUSES, "FULFILLED")),
        )
        .first()
    )
    if active_assignment is not None:
        raise HTTPException(
            status_code=409,
            detail="Another organization already has an active assignment for this need",
        )

    assignment.status = "ASSIGNED"
    assignment.updated_at = datetime.now(timezone.utc)
    enqueue_event(
        db,
        "NeedAssigned",
        need_id=assignment.need_id,
        assignment_id=assignment.assignment_id,
        organization_id=assignment.organization_id,
        status="ASSIGNED",
    )

    try:
        db.commit()
        db.refresh(assignment)
        return assignment
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Another assignment was approved for this need at the same time",
        )


@app.post("/assignments/{assignment_id}/reject", response_model=AssignmentOut)
def reject_assignment(
    assignment_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assignment = (
        db.query(Assignment)
        .filter(Assignment.assignment_id == assignment_id)
        .with_for_update()
        .first()
    )
    if assignment is None:
        raise HTTPException(status_code=404, detail="Assignment not found")

    need = db.query(Need).filter(Need.need_id == assignment.need_id).first()
    if need is None:
        raise HTTPException(status_code=404, detail="Need not found")

    require_shelter_manager(user, need)

    if assignment.status != "PENDING":
        raise HTTPException(status_code=409, detail="Only pending requests can be rejected")

    assignment.status = "REJECTED"
    assignment.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(assignment)
    return assignment


@app.post("/assignments/{assignment_id}/cancel", response_model=AssignmentOut)
def cancel_assignment(
    assignment_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assignment = (
        db.query(Assignment)
        .filter(Assignment.assignment_id == assignment_id)
        .with_for_update()
        .first()
    )
    if assignment is None:
        raise HTTPException(status_code=404, detail="Assignment not found")

    need = (
        db.query(Need)
        .filter(Need.need_id == assignment.need_id)
        .with_for_update()
        .first()
    )
    if need is None:
        raise HTTPException(status_code=404, detail="Need not found")

    if user.role == "ADMIN":
        pass
    elif user.role == "ORG_MANAGER":
        require_organization_owner(user, assignment.organization_id)
    elif user.role == "SHELTER_MANAGER":
        require_shelter_manager(user, need)
    else:
        raise HTTPException(status_code=403, detail="Access denied")

    if assignment.status not in ("PENDING", *ACTIVE_STATUSES):
        raise HTTPException(
            status_code=409,
            detail="Only pending or active assignments can be cancelled",
        )

    delivered_quantity = (
        db.query(func.coalesce(func.sum(Delivery.quantity), 0))
        .filter(Delivery.assignment_id == assignment.assignment_id)
        .scalar()
    )
    if Decimal(str(delivered_quantity or 0)) > Decimal("0"):
        raise HTTPException(
            status_code=409,
            detail="An assignment with recorded deliveries cannot be cancelled",
        )

    previous_status = assignment.status
    assignment.status = "CANCELLED"
    assignment.updated_at = datetime.now(timezone.utc)

    # A pending request has not changed the need's status, so it needs no event.
    if previous_status in ACTIVE_STATUSES:
        enqueue_event(
            db,
            "AssignmentCancelled",
            need_id=assignment.need_id,
            assignment_id=assignment.assignment_id,
            organization_id=assignment.organization_id,
            status="OPEN",
        )

    db.commit()
    db.refresh(assignment)
    return assignment


@app.post(
    "/assignments/{assignment_id}/deliveries",
    response_model=DeliveryResult,
    status_code=201,
)
def create_delivery(
    assignment_id: int,
    payload: DeliveryCreate,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assignment = (
        db.query(Assignment)
        .filter(Assignment.assignment_id == assignment_id)
        .with_for_update()
        .first()
    )
    if assignment is None:
        raise HTTPException(status_code=404, detail="Assignment not found")

    require_organization_owner(user, assignment.organization_id)

    need = (
        db.query(Need)
        .filter(Need.need_id == assignment.need_id)
        .with_for_update()
        .first()
    )
    if need is None:
        raise HTTPException(status_code=404, detail="Need not found")

    if assignment.status not in ACTIVE_STATUSES:
        raise HTTPException(
            status_code=409,
            detail="Deliveries can only be recorded for assigned or in-progress assignments",
        )

    delivered_before = (
        db.query(func.coalesce(func.sum(Delivery.quantity), 0))
        .filter(Delivery.assignment_id == assignment.assignment_id)
        .scalar()
    )
    delivered_before = Decimal(str(delivered_before or 0))
    required_quantity = Decimal(str(need.quantity))
    new_total = delivered_before + payload.quantity

    if new_total > required_quantity:
        raise HTTPException(
            status_code=409,
            detail="The delivery quantity exceeds the remaining need",
        )

    delivery = Delivery(
        assignment_id=assignment.assignment_id,
        quantity=payload.quantity,
    )
    db.add(delivery)
    db.flush()

    if new_total == required_quantity:
        assignment.status = "FULFILLED"
        enqueue_event(
            db,
            "NeedFulfilled",
            need_id=assignment.need_id,
            assignment_id=assignment.assignment_id,
            organization_id=assignment.organization_id,
            status="FULFILLED",
        )
    else:
        assignment.status = "IN_PROGRESS"

    assignment.updated_at = datetime.now(timezone.utc)

    try:
        db.commit()
        db.refresh(delivery)
        db.refresh(assignment)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Delivery conflicts with the current assignment")

    remaining = required_quantity - new_total
    return DeliveryResult(
        delivery_id=delivery.delivery_id,
        assignment_id=delivery.assignment_id,
        quantity=delivery.quantity,
        delivery_date=delivery.delivery_date,
        assignment_status=assignment.status,
        total_delivered=new_total,
        remaining_quantity=remaining,
    )


@app.get(
    "/assignments/{assignment_id}/deliveries",
    response_model=list[DeliveryOut],
)
def list_deliveries(
    assignment_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assignment = get_assignment_for_user(db, assignment_id, user)
    return (
        db.query(Delivery)
        .filter(Delivery.assignment_id == assignment.assignment_id)
        .order_by(Delivery.delivery_id.asc())
        .all()
    )

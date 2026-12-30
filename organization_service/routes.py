from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from auth_service.models import User
from database.database import get_db
from organization_service.auth import require_roles
from organization_service.models import Organization, OrganizationCreate, OrganizationOut

router = APIRouter()


@router.post("/organizations", response_model=OrganizationOut, status_code=201)
def create_organization(
    payload: OrganizationCreate,
    current_user: dict = Depends(require_roles("ADMIN", "ORGANIZATION")),
    db: Session = Depends(get_db),
):
    manager = None
    if current_user["role"] == "ORG_MANAGER":
        # lock the user row so one manager cannot create two organizations at once
        manager = db.query(User).filter(User.user_id == current_user["user_id"]).with_for_update().first()
        if manager is None:
            raise HTTPException(status_code=404, detail="User not found")
        if manager.organization_id is not None:
            raise HTTPException(status_code=403, detail="You already have an organization")

    organization = Organization(**payload.model_dump())
    try:
        db.add(organization)
        db.flush()
        if manager is not None:
            manager.organization_id = organization.organization_id
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Organization name or email already exists")
    db.refresh(organization)
    return organization


@router.get("/organizations", response_model=list[OrganizationOut])
def list_organizations(db: Session = Depends(get_db)):
    return db.query(Organization).order_by(Organization.organization_id).all()


@router.get("/organizations/{organization_id}", response_model=OrganizationOut)
def get_organization(organization_id: int, db: Session = Depends(get_db)):
    organization = db.get(Organization, organization_id)
    if organization is None:
        raise HTTPException(status_code=404, detail="Organization not found")
    return organization

import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from typing import List
try:
    from models import Organization, OrganizationCreate
except ImportError:
    from organization_service.models import Organization, OrganizationCreate

from shared.auth import verify_token, require_roles

router = APIRouter()
db_organizations: dict[str, Organization] = {}

@router.post("/organizations", response_model=Organization, status_code=status.HTTP_201_CREATED)
def create_organization(
    payload: OrganizationCreate,
    user: dict = Depends(require_roles(["ADMIN", "ORGANIZATION", "ORG_MANAGER"]))
):
    org_id = f"org-{uuid.uuid4().hex[:8]}"
    org = Organization(id=org_id, manager_id=user["sub"], **payload.model_dump())
    db_organizations[org_id] = org
    return org

@router.get("/organizations", response_model=List[Organization])
def list_organizations():
    return list(db_organizations.values())

@router.get("/organizations/{org_id}", response_model=Organization)
def get_organization(org_id: str):
    if org_id not in db_organizations:
        raise HTTPException(status_code=404, detail="Organization not found")
    return db_organizations[org_id]

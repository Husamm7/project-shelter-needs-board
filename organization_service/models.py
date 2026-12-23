from pydantic import BaseModel, Field

class OrganizationCreate(BaseModel):
    name: str = Field(..., example="Palestine Red Crescent Society")
    org_type: str = Field(..., example="NGO")
    contact_email: str = Field(..., example="relief@prcs.ps")
    capacity_level: str = Field(..., example="HIGH")

class Organization(OrganizationCreate):
    id: str
    manager_id: str

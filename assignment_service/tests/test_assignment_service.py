import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal

os.environ["JWT_SECRET"] = "assignment-service-test-secret-key-2026"
os.environ["ASSIGNMENT_OUTBOX_WORKER_ENABLED"] = "false"

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database.database import Base, get_db
from assignment_service.main import app
from assignment_service.models import Need, Organization, Shelter, OutboxEvent


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    db = TestingSessionLocal()
    db.add(Shelter(shelter_id=1, name="Test Shelter", location="Gaza", capacity=100))
    db.add_all([
        Organization(
            organization_id=1,
            name="Org One",
            contact_email="one@example.test",
        ),
        Organization(
            organization_id=2,
            name="Org Two",
            contact_email="two@example.test",
        ),
    ])
    db.add_all([
        Need(
            need_id=1,
            shelter_id=1,
            description="Water",
            category="WATER",
            quantity=Decimal("10.00"),
            unit="liters",
            status="OPEN",
        ),
        Need(
            need_id=2,
            shelter_id=1,
            description="Food",
            category="FOOD",
            quantity=Decimal("20.00"),
            unit="boxes",
            status="OPEN",
        ),
    ])
    db.commit()
    db.close()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def token(role, user_id, shelter_id=None, organization_id=None):
    return jwt.encode(
        {
            "sub": str(user_id),
            "role": role,
            "shelter_id": shelter_id,
            "organization_id": organization_id,
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        },
        "assignment-service-test-secret-key-2026",
        algorithm="HS256",
    )


def test_request_idempotency_approval_and_delivery(client):
    org_headers = {
        "Authorization": f"Bearer {token('ORGANIZATION', 11, organization_id=1)}",
        "Idempotency-Key": "request-water-0001",
    }

    first = client.post("/assignments", json={"need_id": 1}, headers=org_headers)
    assert first.status_code == 201
    assignment_id = first.json()["assignment_id"]
    assert first.json()["status"] == "PENDING"

    repeated = client.post("/assignments", json={"need_id": 1}, headers=org_headers)
    assert repeated.status_code == 200
    assert repeated.json()["assignment_id"] == assignment_id

    shelter_headers = {
        "Authorization": f"Bearer {token('SHELTER', 22, shelter_id=1)}"
    }
    approved = client.post(
        f"/assignments/{assignment_id}/approve",
        headers=shelter_headers,
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "ASSIGNED"

    delivery = client.post(
        f"/assignments/{assignment_id}/deliveries",
        json={"quantity": "10.00"},
        headers={"Authorization": org_headers["Authorization"]},
    )
    assert delivery.status_code == 201
    assert delivery.json()["assignment_status"] == "FULFILLED"
    assert delivery.json()["remaining_quantity"] == "0.00"


def test_only_one_active_assignment_per_need(client):
    org_one = {
        "Authorization": f"Bearer {token('ORGANIZATION', 11, organization_id=1)}",
        "Idempotency-Key": "food-request-org1",
    }
    org_two = {
        "Authorization": f"Bearer {token('ORGANIZATION', 12, organization_id=2)}",
        "Idempotency-Key": "food-request-org2",
    }

    first = client.post("/assignments", json={"need_id": 2}, headers=org_one)
    second = client.post("/assignments", json={"need_id": 2}, headers=org_two)
    assert first.status_code == 201
    assert second.status_code == 201

    shelter_headers = {
        "Authorization": f"Bearer {token('SHELTER', 22, shelter_id=1)}"
    }
    first_approval = client.post(
        f"/assignments/{first.json()['assignment_id']}/approve",
        headers=shelter_headers,
    )
    second_approval = client.post(
        f"/assignments/{second.json()['assignment_id']}/approve",
        headers=shelter_headers,
    )

    assert first_approval.status_code == 200
    assert second_approval.status_code == 409


def test_wrong_shelter_cannot_approve(client):
    org_headers = {
        "Authorization": f"Bearer {token('ORGANIZATION', 11, organization_id=1)}",
        "Idempotency-Key": "water-request-wrong-shelter",
    }
    created = client.post("/assignments", json={"need_id": 1}, headers=org_headers)
    assignment_id = created.json()["assignment_id"]

    other_shelter = {
        "Authorization": f"Bearer {token('SHELTER', 33, shelter_id=999)}"
    }
    response = client.post(
        f"/assignments/{assignment_id}/approve",
        headers=other_shelter,
    )
    assert response.status_code == 403

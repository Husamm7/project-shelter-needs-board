from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)

from database.database import Base


# PostgreSQL keeps BIGINT identifiers; SQLite tests need INTEGER rowids.
PK_TYPE = BigInteger().with_variant(Integer, "sqlite")


class Shelter(Base):
    """Read-only mapping of the shelters table owned by Shelter Service."""

    __tablename__ = "shelters"

    shelter_id = Column(PK_TYPE, primary_key=True)
    name = Column(String(200), nullable=False)
    location = Column(String(250), nullable=False)
    capacity = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Need(Base):
    """Read-only mapping of the needs table owned by Shelter Service."""

    __tablename__ = "needs"

    need_id = Column(PK_TYPE, primary_key=True)
    shelter_id = Column(BigInteger, ForeignKey("shelters.shelter_id"), nullable=False)
    description = Column(Text, nullable=False)
    category = Column(String(100), nullable=False)
    quantity = Column(Numeric(12, 2), nullable=False)
    unit = Column(String(50), nullable=False)
    status = Column(String(20), nullable=False, server_default="OPEN")
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Organization(Base):
    """Read-only mapping of the organizations table owned by Organization Service."""

    __tablename__ = "organizations"

    organization_id = Column(PK_TYPE, primary_key=True)
    name = Column(String(150), nullable=False)
    contact_email = Column(String(255), nullable=False)
    phone = Column(String(30))
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Assignment(Base):
    __tablename__ = "assignments"

    assignment_id = Column(PK_TYPE, primary_key=True, autoincrement=True)
    need_id = Column(BigInteger, ForeignKey("needs.need_id"), nullable=False)
    organization_id = Column(
        BigInteger,
        ForeignKey("organizations.organization_id"),
        nullable=False,
    )
    # PENDING waits for the shelter manager; active states are protected by a
    # PostgreSQL partial unique index created by the migration.
    status = Column(String(20), nullable=False, default="PENDING", server_default="PENDING")
    assigned = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now())


Index(
    "uq_assignments_one_active_per_need",
    Assignment.need_id,
    unique=True,
    postgresql_where=text("status IN ('ASSIGNED', 'IN_PROGRESS')"),
    sqlite_where=text("status IN ('ASSIGNED', 'IN_PROGRESS')"),
)


class Delivery(Base):
    __tablename__ = "deliveries"

    delivery_id = Column(PK_TYPE, primary_key=True, autoincrement=True)
    assignment_id = Column(
        BigInteger,
        ForeignKey("assignments.assignment_id"),
        nullable=False,
    )
    quantity = Column(Numeric(12, 2), nullable=False)
    delivery_date = Column(DateTime(timezone=True), server_default=func.now())


class IdempotencyRecord(Base):
    __tablename__ = "assignment_idempotency_keys"
    __table_args__ = (
        UniqueConstraint("user_id", "idempotency_key", name="uq_assignment_idempotency_user_key"),
    )

    id = Column(PK_TYPE, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, nullable=False)
    idempotency_key = Column(String(128), nullable=False)
    request_hash = Column(String(64), nullable=False)
    assignment_id = Column(
        BigInteger,
        ForeignKey("assignments.assignment_id"),
        nullable=False,
    )
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class OutboxEvent(Base):
    __tablename__ = "assignment_outbox"

    event_id = Column(PK_TYPE, primary_key=True, autoincrement=True)
    event_type = Column(String(80), nullable=False)
    payload = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    published_at = Column(DateTime(timezone=True))
    attempts = Column(Integer, nullable=False, default=0, server_default="0")
    last_error = Column(Text)

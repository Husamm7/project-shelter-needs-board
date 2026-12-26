from sqlalchemy import (Column,Integer,
    BigInteger, String,  Boolean,
    DateTime,
    ForeignKey,
    CheckConstraint,
    func
)

from database.database import Base


class User(Base):
    __tablename__ = "users"

    user_id = Column(
        BigInteger,
        primary_key=True,
        autoincrement=True
    )

    username = Column(
        String(100),
        unique=True,
        nullable=False
    )

    email = Column(
        String(255),
        unique=True,
        nullable=False
    )

    password_hash = Column(
        String(255),
        nullable=False
    )

    role = Column(
        String(20),
        nullable=False
    )

    shelter_id = Column(
        BigInteger,
        ForeignKey("shelters.shelter_id"),
        nullable=True
    )

    organization_id = Column(
        BigInteger,
        ForeignKey("organizations.organization_id"),
        nullable=True
    )

    is_active = Column(
        Boolean,
        default=True,
        server_default="true",
        nullable=False
    )

    created_at = Column(
        DateTime,
        server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "role IN ('ADMIN', 'SHELTER', 'ORGANIZATION')",
            name="check_user_role"
        ),
    )
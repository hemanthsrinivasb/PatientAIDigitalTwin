from datetime import datetime

from sqlalchemy import (
    Integer,
    String,
    DateTime,
    CheckConstraint,
    func
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column
)

from database import Base


class User(Base):

    __tablename__ = "users"

    __table_args__ = (
        CheckConstraint(
            "status IN ('ACTIVE', 'INACTIVE', 'LOCKED')",
            name="ck_users_status"
        ),
    )

    user_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    username: Mapped[str] = mapped_column(
        String,
        unique=True,
        nullable=False
    )

    email: Mapped[str] = mapped_column(
        String,
        unique=True,
        nullable=False
    )

    password_hash: Mapped[str] = mapped_column(
        String,
        nullable=False
    )

    # PATIENT, DOCTOR or ORGANIZATION
    role: Mapped[str] = mapped_column(
        String,
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String,
        nullable=False,
        default="ACTIVE"
    )

    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )

    created_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        server_default=func.current_timestamp()
    )

    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        server_default=func.current_timestamp()
    )

    def to_dict(self):

        return {
            "user_id": self.user_id,
            "username": self.username,
            "email": self.email,
            "status": self.status,
            "role": self.role
        }
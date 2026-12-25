from datetime import datetime

from sqlalchemy import (
    Integer,
    String,
    DateTime,
    ForeignKey,
    func
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column
)

from database import Base


class Organization(Base):

    __tablename__ = "organizations"

    organization_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.user_id"),
        unique=True
    )

    organization_name: Mapped[str] = mapped_column(
        String,
        nullable=False
    )

    contact_person: Mapped[str | None] = mapped_column(
        String
    )

    phone: Mapped[str | None] = mapped_column(
        String
    )

    email: Mapped[str | None] = mapped_column(
        String
    )

    address: Mapped[str | None] = mapped_column(
        String
    )

    created_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        server_default=func.current_timestamp()
    )

    def to_dict(self):

        return {
            "organization_id": self.organization_id,
            "user_id": self.user_id,
            "organization_name": self.organization_name,
            "contact_person": self.contact_person,
            "phone": self.phone,
            "email": self.email,
            "address": self.address
        }
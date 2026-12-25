from datetime import datetime

from sqlalchemy import (
    Integer,
    String,
    Text,
    DateTime,
    Numeric,
    ForeignKey
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column
)

from database import Base


class SpecialistRecommendation(Base):

    __tablename__ = "specialist_recommendations"

    recommendation_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    patient_id: Mapped[int | None] = mapped_column(
        ForeignKey("patients.patient_id")
    )

    specialty_id: Mapped[int | None] = mapped_column(
        ForeignKey("specialties.specialty_id")
    )

    confidence_score: Mapped[float | None] = mapped_column(
        Numeric(5, 2)
    )

    rationale: Mapped[str | None] = mapped_column(
        Text
    )

    generated_at: Mapped[datetime | None] = mapped_column(
        DateTime
    )
from sqlalchemy import select

from database import get_session

from models.repository_entities import (
    Specialty,
    Department
)


class RegistrationRepository:

    @staticmethod
    def get_all_specialties():
        """
        Retrieve available specialties,
        ordered alphabetically.
        """

        with get_session() as session:

            stmt = (
                select(
                    Specialty.specialty_id,
                    Specialty.specialty_name
                )
                .order_by(
                    Specialty.specialty_name.asc()
                )
            )

            return session.execute(stmt).all()

    @staticmethod
    def get_department_by_name(department_name):
        """
        Retrieve department ID using
        department name.

        Returns:
            department_id or None
        """

        with get_session() as session:

            stmt = (
                select(Department.department_id)
                .where(
                    Department.department_name
                    == department_name
                )
            )

            return session.execute(
                stmt
            ).scalar_one_or_none()
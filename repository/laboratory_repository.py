from sqlalchemy import select, func, update, delete

from database import get_session
from models.repository_entities import Laboratory


class LaboratoryRepository:

    @staticmethod
    def create_laboratory(
        organization_id,
        laboratory_name,
        license_number,
        contact_person,
        phone,
        email,
        address,
        status="ACTIVE"
    ):

        with get_session() as session:
            laboratory = Laboratory(
                organization_id=organization_id,
                laboratory_name=laboratory_name,
                license_number=license_number,
                contact_person=contact_person,
                phone=phone,
                email=email,
                address=address,
                status=status
            )

            session.add(laboratory)
            session.commit()

            return laboratory.laboratory_id

    @staticmethod
    def laboratory_exists(organization_id, laboratory_name):

        with get_session() as session:
            stmt = select(Laboratory.laboratory_id).where(
                Laboratory.organization_id == organization_id,
                Laboratory.laboratory_name == laboratory_name
            )

            return session.scalar(stmt) is not None

    @staticmethod
    def get_laboratory_by_id(laboratory_id):

        with get_session() as session:
            return session.get(Laboratory, laboratory_id)

    @staticmethod
    def get_laboratories_by_organization(organization_id):

        with get_session() as session:
            stmt = (
                select(
                    Laboratory.laboratory_id,
                    Laboratory.laboratory_name,
                    Laboratory.license_number,
                    Laboratory.contact_person,
                    Laboratory.phone,
                    Laboratory.email,
                    Laboratory.status,
                    Laboratory.created_at
                )
                .where(Laboratory.organization_id == organization_id)
                .order_by(Laboratory.laboratory_name)
            )

            return [tuple(row) for row in session.execute(stmt).all()]

    @staticmethod
    def laboratory_belongs_to_organization(
        organization_id,
        laboratory_id
    ):

        with get_session() as session:
            stmt = select(Laboratory.laboratory_id).where(
                Laboratory.laboratory_id == laboratory_id,
                Laboratory.organization_id == organization_id
            )

            return session.scalar(stmt) is not None

    @staticmethod
    def update_laboratory(
        laboratory_id,
        contact_person,
        phone,
        email,
        address,
        status
    ):

        with get_session() as session:
            result = session.execute(
                update(Laboratory)
                .where(Laboratory.laboratory_id == laboratory_id)
                .values(
                    contact_person=contact_person,
                    phone=phone,
                    email=email,
                    address=address,
                    status=status
                )
            )

            session.commit()
            return result.rowcount > 0

    @staticmethod
    def delete_laboratory(laboratory_id):

        with get_session() as session:
            result = session.execute(
                delete(Laboratory).where(
                    Laboratory.laboratory_id == laboratory_id
                )
            )

            session.commit()
            return result.rowcount > 0

    @staticmethod
    def get_active_laboratories(organization_id):

        with get_session() as session:
            stmt = (
                select(
                    Laboratory.laboratory_id,
                    Laboratory.laboratory_name,
                    Laboratory.contact_person,
                    Laboratory.phone
                )
                .where(
                    Laboratory.organization_id == organization_id,
                    Laboratory.status == "ACTIVE"
                )
                .order_by(Laboratory.laboratory_name)
            )

            return [tuple(row) for row in session.execute(stmt).all()]

    @staticmethod
    def get_laboratory_statistics(organization_id):

        with get_session() as session:
            total_labs = session.scalar(
                select(func.count(Laboratory.laboratory_id))
                .where(Laboratory.organization_id == organization_id)
            )

            active_labs = session.scalar(
                select(func.count(Laboratory.laboratory_id))
                .where(
                    Laboratory.organization_id == organization_id,
                    Laboratory.status == "ACTIVE"
                )
            )

            return {
                "total_labs": total_labs,
                "active_labs": active_labs
            }
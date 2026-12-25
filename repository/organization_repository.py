from sqlalchemy import select, update, delete, func

from database import get_session

from models.organization import Organization
from models.doctor import Doctor

from models.repository_entities import (
    Specialty,
    Department,
    Laboratory,
    OrganizationProvider,
    OrganizationDepartment,
    ProviderDepartmentMap
)


class OrganizationRepository:

    @staticmethod
    def create_organization(
        user_id,
        organization_name,
        contact_person,
        phone,
        email,
        address
    ):

        with get_session() as session:
            organization = Organization(
                user_id=user_id,
                organization_name=organization_name,
                contact_person=contact_person,
                phone=phone,
                email=email,
                address=address
            )

            session.add(organization)
            session.commit()

            return organization.organization_id

    @staticmethod
    def get_by_user_id(user_id):

        with get_session() as session:
            return session.scalar(
                select(Organization).where(
                    Organization.user_id == user_id
                )
            )

    @staticmethod
    def get_by_id(organization_id):

        with get_session() as session:
            return session.get(Organization, organization_id)

    @staticmethod
    def update_organization(
        organization_id,
        contact_person,
        phone,
        email,
        address
    ):

        with get_session() as session:
            result = session.execute(
                update(Organization)
                .where(
                    Organization.organization_id == organization_id
                )
                .values(
                    contact_person=contact_person,
                    phone=phone,
                    email=email,
                    address=address
                )
            )

            session.commit()
            return result.rowcount > 0

    @staticmethod
    def provider_belongs_to_organization(
        organization_id,
        provider_id
    ):

        with get_session() as session:
            stmt = select(
                OrganizationProvider.organization_provider_id
            ).where(
                OrganizationProvider.organization_id == organization_id,
                OrganizationProvider.provider_id == provider_id
            )

            return session.scalar(stmt) is not None

    @staticmethod
    def add_provider_to_organization(
        organization_id,
        provider_id,
        employment_type,
        joined_on,
        status="ACTIVE"
    ):

        with get_session() as session:
            association = OrganizationProvider(
                organization_id=organization_id,
                provider_id=provider_id,
                employment_type=employment_type,
                joined_on=joined_on,
                status=status
            )

            session.add(association)
            session.commit()

            return association.organization_provider_id

    @staticmethod
    def get_organization_doctors(organization_id):

        with get_session() as session:
            stmt = (
                select(
                    Doctor.provider_id,
                    Doctor.first_name,
                    Doctor.last_name,
                    Doctor.license_number,
                    Specialty.specialty_name,
                    Doctor.phone,
                    Doctor.years_of_experience,
                    OrganizationProvider.employment_type,
                    OrganizationProvider.status,
                    OrganizationProvider.joined_on
                )
                .join(
                    OrganizationProvider,
                    OrganizationProvider.provider_id == Doctor.provider_id
                )
                .join(
                    Specialty,
                    Specialty.specialty_id == Doctor.specialty_id
                )
                .where(
                    OrganizationProvider.organization_id == organization_id
                )
                .order_by(Doctor.first_name)
            )

            return [tuple(row) for row in session.execute(stmt).all()]

    @staticmethod
    def doctor_owned_by_organization(
        organization_id,
        provider_id
    ):

        with get_session() as session:
            return session.scalar(
                select(OrganizationProvider.organization_provider_id)
                .where(
                    OrganizationProvider.organization_id == organization_id,
                    OrganizationProvider.provider_id == provider_id
                )
            )

    @staticmethod
    def update_provider_association(
        organization_id,
        provider_id,
        employment_type,
        status
    ):

        with get_session() as session:
            result = session.execute(
                update(OrganizationProvider)
                .where(
                    OrganizationProvider.organization_id == organization_id,
                    OrganizationProvider.provider_id == provider_id
                )
                .values(
                    employment_type=employment_type,
                    status=status
                )
            )

            session.commit()
            return result.rowcount > 0

    @staticmethod
    def remove_provider_association(
        organization_id,
        provider_id
    ):

        with get_session() as session:
            result = session.execute(
                delete(OrganizationProvider).where(
                    OrganizationProvider.organization_id == organization_id,
                    OrganizationProvider.provider_id == provider_id
                )
            )

            session.commit()
            return result.rowcount > 0

    @staticmethod
    def get_organization_overview(organization_id):

        with get_session() as session:
            doctor_count = session.scalar(
                select(func.count(
                    OrganizationProvider.organization_provider_id
                )).where(
                    OrganizationProvider.organization_id == organization_id
                )
            )

            laboratory_count = session.scalar(
                select(func.count(Laboratory.laboratory_id))
                .where(
                    Laboratory.organization_id == organization_id
                )
            )

            return {
                "doctor_count": doctor_count,
                "laboratory_count": laboratory_count
            }

    @staticmethod
    def create_department(
        organization_id,
        department_name,
        description
    ):

        with get_session() as session:
            department = OrganizationDepartment(
                organization_id=organization_id,
                department_name=department_name,
                description=description
            )

            session.add(department)
            session.commit()

            return department.department_id

    @staticmethod
    def get_departments(organization_id):

        with get_session() as session:
            stmt = (
                select(
                    OrganizationDepartment.department_id,
                    OrganizationDepartment.department_name,
                    OrganizationDepartment.description
                )
                .where(
                    OrganizationDepartment.organization_id == organization_id
                )
                .order_by(OrganizationDepartment.department_name)
            )

            return [tuple(row) for row in session.execute(stmt).all()]

    @staticmethod
    def delete_department(department_id):

        with get_session() as session:
            result = session.execute(
                delete(OrganizationDepartment).where(
                    OrganizationDepartment.department_id == department_id
                )
            )

            session.commit()
            return result.rowcount > 0

    @staticmethod
    def assign_provider_to_department(
        provider_id,
        department_id
    ):

        with get_session() as session:
            mapping = ProviderDepartmentMap(
                provider_id=provider_id,
                department_id=department_id
            )

            session.add(mapping)
            session.commit()

            return mapping.provider_department_id

    @staticmethod
    def get_department_providers(department_id):

        with get_session() as session:
            stmt = (
                select(
                    Doctor.provider_id,
                    Doctor.first_name,
                    Doctor.last_name,
                    Department.department_name
                )
                .join(
                    ProviderDepartmentMap,
                    ProviderDepartmentMap.provider_id == Doctor.provider_id
                )
                .outerjoin(
                    Department,
                    Department.department_id == Doctor.department_id
                )
                .where(
                    ProviderDepartmentMap.department_id == department_id
                )
            )

            return [tuple(row) for row in session.execute(stmt).all()]
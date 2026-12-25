"""Organization persistence against a real temporary database."""
from datetime import date

import pytest

from conftest import make_doctor
from repository.auth_repository import AuthRepository
from repository.organization_repository import OrganizationRepository as Repo


@pytest.fixture
def org(db):
    user = AuthRepository.register_organization(
        "org_u", "org@test.local", "x", "Test Hospital", "Contact", "9200000001", "Street")
    return user["user_id"], Repo.get_by_user_id(user["user_id"]).organization_id


@pytest.fixture
def linked(org):
    make_doctor()
    Repo.add_provider_to_organization(org[1], 1, "FULL_TIME", date(2026, 1, 1))
    return org[1]


def test_create_organization(db):
    from database import get_session
    from models.user import User
    with get_session() as session, session.begin():
        row = User(username="u", email="u@test.local", password_hash="x",
                   role="ORGANIZATION", status="ACTIVE")
        session.add(row)
    organization_id = Repo.create_organization(
        row.user_id, "Apollo", "John", "9876543210", "john@test.local", "Hyderabad")
    assert Repo.get_by_id(organization_id).organization_name == "Apollo"


def test_get_organization(org):
    user_id, organization_id = org
    assert Repo.get_by_user_id(user_id).organization_id == organization_id
    assert Repo.get_by_id(organization_id).organization_name == "Test Hospital"
    assert Repo.get_by_user_id(999) is None and Repo.get_by_id(999) is None


def test_update_organization(org):
    assert Repo.update_organization(org[1], "New", "9000000000", "n@test.local", "Road")
    assert Repo.get_by_id(org[1]).contact_person == "New"
    assert not Repo.update_organization(999, "New", "9000000000", "n@test.local", "Road")


def test_add_and_list_providers(linked):
    assert Repo.provider_belongs_to_organization(linked, 1)
    assert not Repo.provider_belongs_to_organization(linked, 999)
    assert Repo.doctor_owned_by_organization(linked, 1)
    assert Repo.doctor_owned_by_organization(linked, 999) is None
    row = Repo.get_organization_doctors(linked)[0]
    assert row[0] == 1 and row[7:9] == ("FULL_TIME", "ACTIVE")


def test_no_providers(org):
    assert Repo.get_organization_doctors(org[1]) == []


def test_update_provider_association(linked):
    assert Repo.update_provider_association(linked, 1, "PART_TIME", "INACTIVE")
    assert Repo.get_organization_doctors(linked)[0][7:9] == ("PART_TIME", "INACTIVE")
    assert not Repo.update_provider_association(linked, 999, "PART_TIME", "ACTIVE")


def test_remove_provider_association(linked):
    assert Repo.remove_provider_association(linked, 1)
    assert not Repo.remove_provider_association(linked, 1)


def test_overview(linked):
    assert Repo.get_organization_overview(linked) == {"doctor_count": 1, "laboratory_count": 0}


def test_departments(linked):
    department = Repo.create_department(linked, "Cardio", "Heart")
    assert Repo.get_departments(linked) == [(department, "Cardio", "Heart")]
    Repo.assign_provider_to_department(1, department)
    assert Repo.get_department_providers(department)[0][0] == 1
    assert not Repo.delete_department(999)

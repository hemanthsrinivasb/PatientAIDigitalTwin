import pyotp
from helpers import PASSWORD, ok

from app.models.web import AuthSession, UserSecurity
from database import SessionLocal
from models.document_entities import AuditLog
from models.user import User
from services.auth_service import AuthService


def login(client, email, password=PASSWORD):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_register_login_me_and_logout(world, client):
    patient = world.patient()
    assert patient.me["role"] == "PATIENT" and patient.me["patient_id"]
    again = world.login(patient.email)
    ok(again.post("/auth/logout"), 204)
    assert again.get("/auth/me").status_code == 401
    assert patient.get("/auth/me").status_code == 200  # other session unaffected


def test_registration_rejects_weak_password_duplicate_and_extra_fields(world, client):
    patient = world.patient()
    body = {"email": patient.email, "password": PASSWORD, "first_name": "A", "last_name": "B",
            "date_of_birth": "1990-01-01", "gender": "OTHER"}
    assert client.post("/api/v1/auth/register/patient", json=body).status_code == 409
    weak = client.post("/api/v1/auth/register/patient",
                       json={**body, "email": "weak@test.local", "password": "secretpw"})
    assert weak.status_code == 422 and "secretpw" not in weak.text
    assert client.post("/api/v1/auth/register/patient",
                       json={**body, "email": "x@test.local", "role": "ADMIN"}).status_code == 422


def test_unknown_email_and_wrong_password_look_the_same(world, client):
    patient = world.patient()
    wrong, unknown = login(client, patient.email, "nope"), login(client, "none@test.local", "nope")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_account_locks_after_repeated_failures(world, client):
    patient = world.patient()
    for _ in range(5):
        login(client, patient.email, "wrong")
    assert login(client, patient.email).status_code == 401
    with SessionLocal() as db:
        assert db.get(UserSecurity, patient.me["user_id"]).locked_until


def test_console_password_hash_is_accepted_and_upgraded(world, client):
    patient = world.patient()
    with SessionLocal() as db, db.begin():
        db.get(User, patient.me["user_id"]).password_hash = AuthService.create_password_hash(PASSWORD)
    ok(login(client, patient.email))
    with SessionLocal() as db:
        assert db.get(User, patient.me["user_id"]).password_hash.startswith("scrypt$")


def test_refresh_rotates_and_reuse_ends_the_session(world):
    patient = world.patient()
    old = patient.client.cookies["refresh_token"]
    ok(patient.client.post("/api/v1/auth/refresh"))
    assert patient.client.cookies["refresh_token"] != old
    from datetime import timedelta
    with SessionLocal() as db, db.begin():
        session = db.query(AuthSession).filter_by(user_id=patient.me["user_id"]).one()
        session.rotated_at -= timedelta(minutes=5)
    patient.client.cookies.clear()
    stolen = patient.client.post("/api/v1/auth/refresh", headers={"Cookie": f"refresh_token={old}"})
    assert stolen.status_code == 401
    assert patient.get("/auth/me").status_code == 401


def test_refresh_refuses_other_websites(world):
    patient = world.patient()
    response = patient.client.post("/api/v1/auth/refresh", headers={"Origin": "https://evil.example"})
    assert response.status_code == 403


def test_two_step_verification(world, client):
    patient = world.patient()
    secret = ok(patient.post("/auth/mfa/setup"))["secret"]
    code = pyotp.TOTP(secret).now()
    ok(patient.post("/auth/mfa/enable", {"code": code}), 204)
    challenge = ok(login(client, patient.email))
    assert challenge["mfa_required"] and "access_token" not in challenge

    def verify(value):
        return client.post("/api/v1/auth/login/verify",
                           json={"challenge": challenge["challenge"], "code": value})
    assert verify(code).status_code == 401  # each code works once
    import time
    ok(verify(pyotp.TOTP(secret).at(int(time.time()) + 30)))


def test_password_change_ends_other_sessions(world):
    patient = world.patient()
    other = world.login(patient.email)
    assert patient.post("/auth/password", {"current_password": "bad",
                                           "new_password": "Another-Pass-2"}).status_code == 400
    ok(patient.post("/auth/password", {"current_password": PASSWORD,
                                       "new_password": "Another-Pass-2"}), 204)
    assert other.get("/auth/me").status_code == 401
    assert patient.get("/auth/me").status_code == 200


def test_login_events_are_audited(world, client):
    patient = world.patient()
    login(client, patient.email, "wrong")
    login(client, patient.email)
    with SessionLocal() as db:
        actions = [a for (a,) in db.query(AuditLog.action).filter_by(user_id=patient.me["user_id"])]
    assert {"REGISTER", "LOGIN_FAILED", "LOGIN"} <= set(actions)


def test_every_api_route_needs_a_login(client):
    public = {"/api/v1/auth/login", "/api/v1/auth/login/verify", "/api/v1/auth/refresh",
              "/api/v1/directory/specialties", "/health"}
    for path, methods in client.app.openapi()["paths"].items():
        if path in public or "/register/" in path:
            continue
        for method in methods:
            url = path
            while "{" in url:
                url = url[:url.index("{")] + "1" + url[url.index("}") + 1:]
            assert client.request(method.upper(), url).status_code == 401, (method, path)

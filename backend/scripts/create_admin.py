"""Create an administrator. The password is typed, never passed on the command line."""
import getpass

import _bootstrap  # noqa: F401
from fastapi import HTTPException
from pydantic import ValidationError

from app.api.v1.auth import Account, create_user
from app.models.web import StaffProfile
from database import SessionLocal


def main():
    try:
        account = Account(
            email=input("Email: "), first_name=input("First name: "), last_name=input("Last name: "),
            password=getpass.getpass("Password (10+ characters, upper, lower, number): "))
        if getpass.getpass("Repeat password: ") != account.password:
            raise SystemExit("The passwords differ.")
        with SessionLocal() as db, db.begin():
            user = create_user(db, account, "ADMIN")
            db.add(StaffProfile(user_id=user.user_id, first_name=account.first_name,
                                last_name=account.last_name))
    except ValidationError as error:
        raise SystemExit("\n".join(e["msg"] for e in error.errors())) from None
    except HTTPException as error:
        raise SystemExit(error.detail) from None
    print(f"Administrator {account.email} created.")


if __name__ == "__main__":
    main()

from datetime import datetime

from sqlalchemy import select, update

from database import get_session
from models.user import User


class UserRepository:

    @staticmethod
    def create_user(
        username,
        email,
        password_hash,
        role,
        status="ACTIVE"
    ):

        with get_session() as session:
            user = User(
                username=username,
                email=email,
                password_hash=password_hash,
                role=role,
                status=status
            )

            session.add(user)
            session.commit()

            return user.user_id

    @staticmethod
    def get_by_email(email):

        with get_session() as session:
            return session.scalar(
                select(User).where(
                    User.email == email
                )
            )

    @staticmethod
    def get_by_id(user_id):

        with get_session() as session:
            return session.get(User, user_id)

    @staticmethod
    def update_last_login(user_id):

        with get_session() as session:
            session.execute(
                update(User)
                .where(User.user_id == user_id)
                .values(
                    last_login_at=datetime.now()
                )
            )

            session.commit()

    @staticmethod
    def update_password(user_id, password_hash):

        with get_session() as session:
            session.execute(
                update(User)
                .where(User.user_id == user_id)
                .values(
                    password_hash=password_hash,
                    updated_at=datetime.now()
                )
            )

            session.commit()
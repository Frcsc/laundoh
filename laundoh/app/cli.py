import argparse
import asyncio
import getpass
import sys

from pydantic import ValidationError
from sqlalchemy import select

from app.core.config import SessionLocal
from app.core.security import get_hashed_password, get_user
from app.models.user import User, UserProfile
from app.schemas.user import UserSchema


async def create_superadmin(db, email: str, password: str) -> User:
    if await db.scalar(select(User.id).filter_by(is_superadmin=True)):
        raise ValueError("A super-admin already exists")
    if await get_user(db, email):
        raise ValueError("An account with this email already exists")
    user = User(
        email=email,
        password=get_hashed_password(password),
        is_superadmin=True,
        profile=UserProfile(),
    )
    db.add(user)
    await db.commit()
    return user


async def _run_create_superadmin(email: str, password: str) -> User:
    async with SessionLocal() as db:
        return await create_superadmin(db, email, password)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create-superadmin", help="Create a super-admin")
    create.add_argument("--email", required=True)
    args = parser.parse_args()

    password = getpass.getpass("Password: ")
    if password != getpass.getpass("Password (again): "):
        sys.exit("Passwords don't match")

    try:
        payload = UserSchema(email=args.email, password=password)
    except ValidationError as exc:
        sys.exit("; ".join(error["msg"] for error in exc.errors()))

    try:
        user = asyncio.run(_run_create_superadmin(payload.email, payload.password))
    except ValueError as exc:
        sys.exit(str(exc))
    print(f"Created super-admin {user.email}")


if __name__ == "__main__":
    main()

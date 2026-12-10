"""Create THE admin account (only one is allowed).

Run from the backend folder:   python -m scripts.create_admin
"""
import argparse
import getpass
import sys

from app import models  # noqa: F401
from app.database import Base, SessionLocal, engine
from app.errors import AppError
from app.services.auth import create_first_admin


def main() -> int:
    parser = argparse.ArgumentParser(description="Create the single admin account")
    parser.add_argument("--username", required=True)
    parser.add_argument("--email", required=True)
    args = parser.parse_args()

    password = getpass.getpass("Password (min 8 chars, letter + digit): ")
    if password != getpass.getpass("Confirm password: "):
        print("Passwords do not match.")
        return 1

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        try:
            admin = create_first_admin(db, username=args.username, email=args.email, password=password)
        except AppError as e:
            print(f"Error: {e.detail}")
            return 1
    print(f"Admin '{admin.username}' created.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

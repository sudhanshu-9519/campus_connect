"""Create the first administrator account interactively.

    python -m app.create_admin --email you@college.edu --name "Your Name"

The password is read with a hidden prompt (or from CC_ADMIN_PASSWORD for
scripted setups) and is never echoed or logged.
"""

import argparse
import getpass
import os
import sys

from pydantic import ValidationError

from app.db import SessionLocal
from app.models import Role
from app.schemas import AdminUserCreate
from app.services.users import UserRuleError, create_user


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    args = parser.parse_args(argv)

    password = os.environ.get("CC_ADMIN_PASSWORD")
    if not password:
        password = getpass.getpass("New admin password: ")
        if password != getpass.getpass("Repeat password: "):
            print("Passwords do not match.", file=sys.stderr)
            return 1

    try:
        data = AdminUserCreate(full_name=args.name, email=args.email, password=password, role=Role.ADMIN)
    except ValidationError as e:
        for err in e.errors():
            print(f"{err['loc'][0]}: {err['msg']}", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        try:
            user = create_user(db, full_name=data.full_name, email=data.email, password=data.password, role=Role.ADMIN)
        except UserRuleError as e:
            print(str(e), file=sys.stderr)
            return 1
        db.commit()
        print(f"Admin account created: {user.email}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

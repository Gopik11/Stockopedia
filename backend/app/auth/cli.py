"""Server-side staff command, for when nobody can reach the console yet (a
fresh deployment, or the only superadmin locked out):

    docker compose -p <project> exec backend python -m app.auth.cli superadmin-link --email you@example.com

Creates or promotes the account to superadmin and prints a one-time
set-password link: a setup link for an account without a password, a reset
link otherwise. No password is ever passed on the command line or printed.
Set PUBLIC_APP_URL for a complete link; otherwise the path is printed.
"""

import argparse

from sqlalchemy import func, select

from app.auth import password_tokens
from app.auth.security import unusable_password_hash
from app.db.models.user import User
from app.db.session import SessionLocal


def superadmin_link(email: str) -> str:
    email = email.strip()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(func.lower(User.email) == email.lower()))
        if user is None:
            user = User(email=email, password_hash=unusable_password_hash())
            db.add(user)
        user.is_platform_admin = True
        user.platform_role = "superadmin"
        user.disabled_at = None
        db.commit()
        db.refresh(user)
        purpose = "setup" if user.password_hash.endswith("!unusable") else "reset"
        raw, expires_at = password_tokens.issue_token(db, user, purpose)
        return (
            f"{user.email} is a superadmin. One-time {purpose} link "
            f"(expires {expires_at:%Y-%m-%d %H:%M} UTC):\n{password_tokens.link_for(raw)}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.auth.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    link = commands.add_parser("superadmin-link", help="create/promote a superadmin and print a set-password link")
    link.add_argument("--email", required=True)
    args = parser.parse_args()
    if args.command == "superadmin-link":
        print(superadmin_link(args.email))


if __name__ == "__main__":
    main()

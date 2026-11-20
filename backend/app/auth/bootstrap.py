"""Creates (or promotes) the first platform superadmin from env vars at
startup, so a fresh deployment never needs a manual SQL insert to reach
`/platform`. Later staff are added from the console (POST /platform/staff),
not here. Runs once per process start, inside `app.main`'s lifespan — never
during tests, since `TestClient(app)` used without a `with` block (as this
codebase's fixtures do) never triggers ASGI lifespan events.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import password_tokens
from app.auth.security import hash_password, unusable_password_hash
from app.core.config import settings
from app.db.models.user import User


def bootstrap_superadmin(db: Session) -> None:
    email = settings.STOCKNOVA_SUPERADMIN_EMAIL.strip()
    if not email:
        return

    user = db.scalar(select(User).where(User.email == email))
    configured_password = settings.STOCKNOVA_SUPERADMIN_PASSWORD.strip()

    needs_setup_link = False
    if user is None:
        # No password is generated or printed: without a configured one, the
        # account starts unusable and gets a one-time setup link (72h) instead.
        user = User(
            email=email,
            password_hash=hash_password(configured_password) if configured_password else unusable_password_hash(),
        )
        db.add(user)
        needs_setup_link = not configured_password
    elif configured_password:
        user.password_hash = hash_password(configured_password)

    user.is_platform_admin = True
    user.platform_role = "superadmin"
    if user.disabled_at is not None:
        user.disabled_at = None
    db.commit()

    if needs_setup_link:
        raw, _expires = password_tokens.issue_token(db, user, "setup")
        # Stdout only, once, for a brand-new account; single-use and short-lived.
        print(f"[stocknova] Superadmin '{email}' created. Set its password within 72h: {password_tokens.link_for(raw)}")

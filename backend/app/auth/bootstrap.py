"""Creates (or promotes) the first platform superadmin from env vars at
startup, so a fresh deployment never needs a manual SQL insert to reach
`/platform`. Runs once per process start, inside `app.main`'s lifespan — never
during tests, since `TestClient(app)` used without a `with` block (as this
codebase's fixtures do) never triggers ASGI lifespan events.
"""
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import hash_password
from app.core.config import settings
from app.db.models.user import User


def bootstrap_superadmin(db: Session) -> None:
    email = settings.STOCKNOVA_SUPERADMIN_EMAIL.strip()
    if not email:
        return

    user = db.scalar(select(User).where(User.email == email))
    configured_password = settings.STOCKNOVA_SUPERADMIN_PASSWORD.strip()

    if user is None:
        password = configured_password or secrets.token_urlsafe(18)
        user = User(email=email, password_hash=hash_password(password))
        db.add(user)
        if not configured_password:
            # Only ever printed to the process's own stdout, never logged to a
            # file or aggregator — and only the first time, for a brand-new
            # account. Set STOCKNOVA_SUPERADMIN_PASSWORD for a real deployment.
            print(f"[stocknova] Superadmin '{email}' created with generated password: {password}")
    elif configured_password:
        user.password_hash = hash_password(configured_password)

    user.is_platform_admin = True
    user.platform_role = "superadmin"
    if user.disabled_at is not None:
        user.disabled_at = None
    db.commit()

import re
import secrets

import bcrypt


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    if password_hash.endswith("!unusable"):
        return False  # an account that hasn't set a password yet (setup link pending)
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def check_password_strength(value: str) -> str:
    """The one password rule set, shared by registration, set-password and
    change-password: 8-128 characters with at least one letter and one digit."""
    if not 8 <= len(value) <= 128:
        raise ValueError("Password must be 8 to 128 characters")
    if not re.search(r"[A-Za-z]", value):
        raise ValueError("Password must contain at least one letter")
    if not re.search(r"[0-9]", value):
        raise ValueError("Password must contain at least one digit")
    return value


def unusable_password_hash() -> str:
    """A hash no password can match — for accounts created without one (new
    staff), which can only be activated through a one-time setup link."""
    return hash_password(secrets.token_urlsafe(48)) + "!unusable"

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings
from app.core.exceptions import ExternalServiceError

_fernet = Fernet(settings.BROKER_ENCRYPTION_KEY.encode("utf-8"))


def encrypt_value(value: str) -> str:
    return _fernet.encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_value(token: str) -> str:
    try:
        return _fernet.decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ExternalServiceError("Stored broker credential could not be decrypted") from exc

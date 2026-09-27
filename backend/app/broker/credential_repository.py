import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.broker.encryption import decrypt_value, encrypt_value
from app.broker.schemas import BrokerCredentials
from app.db.models.broker_credential import BrokerCredential


class BrokerCredentialRepository:
    """Encrypted-at-rest storage for broker API credentials, scoped to a
    workspace's account — not to whichever individual member connected it, so
    any member with access to a shared firm account can trigger its sync.
    `user_id` is recorded on the row as creator/audit metadata only."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def upsert(
        self,
        org_id: uuid.UUID,
        user_id: uuid.UUID,
        account_id: int,
        credentials: BrokerCredentials,
        broker: str = "alpaca",
    ) -> BrokerCredential:
        existing = self.db.scalar(
            select(BrokerCredential).where(
                BrokerCredential.org_id == org_id,
                BrokerCredential.account_id == account_id,
                BrokerCredential.broker == broker,
            )
        )
        if existing is not None:
            existing.api_key_encrypted = encrypt_value(credentials.api_key)
            existing.api_secret_encrypted = encrypt_value(credentials.api_secret)
            existing.base_url = credentials.base_url
            self.db.commit()
            self.db.refresh(existing)
            return existing

        record = BrokerCredential(
            org_id=org_id,
            user_id=user_id,
            account_id=account_id,
            broker=broker,
            api_key_encrypted=encrypt_value(credentials.api_key),
            api_secret_encrypted=encrypt_value(credentials.api_secret),
            base_url=credentials.base_url,
        )
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return record

    def get(self, org_id: uuid.UUID, account_id: int, broker: str = "alpaca") -> BrokerCredentials | None:
        record = self.db.scalar(
            select(BrokerCredential).where(
                BrokerCredential.org_id == org_id,
                BrokerCredential.account_id == account_id,
                BrokerCredential.broker == broker,
            )
        )
        if record is None:
            return None
        return BrokerCredentials(
            api_key=decrypt_value(record.api_key_encrypted),
            api_secret=decrypt_value(record.api_secret_encrypted),
            base_url=record.base_url,
        )

    def list_all(self) -> list[BrokerCredential]:
        """Unscoped — used only by the periodic background sync job, which runs across
        every user's stored credentials, not a single authenticated request."""
        return list(self.db.scalars(select(BrokerCredential)))

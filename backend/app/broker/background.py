import asyncio
import logging

from app.broker import service
from app.broker.credential_repository import BrokerCredentialRepository
from app.db.session import SessionLocal

logger = logging.getLogger(__name__)


async def run_periodic_sync(interval_seconds: float = 300.0) -> None:
    while True:
        await asyncio.sleep(interval_seconds)
        db = SessionLocal()
        try:
            for credential in BrokerCredentialRepository(db).list_all():
                try:
                    positions_result = service.sync_positions(db, credential.user_id, credential.account_id)
                    if positions_result.errors:
                        logger.warning(
                            "Broker position sync errors for account %s: %s",
                            credential.account_id,
                            positions_result.errors,
                        )
                    trades_result = service.sync_trades(db, credential.user_id, credential.account_id)
                    if trades_result.errors:
                        logger.warning(
                            "Broker trade sync errors for account %s: %s",
                            credential.account_id,
                            trades_result.errors,
                        )
                except Exception:
                    logger.exception("Broker periodic sync failed for account %s", credential.account_id)
        finally:
            db.close()

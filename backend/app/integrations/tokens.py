"""At-rest encryption for third-party OAuth tokens.

Tokens are stored Fernet-encrypted in integration_connections. The key comes
from INTEGRATION_ENCRYPTION_KEY if set, otherwise it is derived from the app
SECRET_KEY so the app works out of the box in dev.
"""
import base64
import hashlib
import logging
import os

from cryptography.fernet import Fernet, InvalidToken

logger = logging.getLogger(__name__)


def _fernet() -> Fernet:
    raw = os.getenv("INTEGRATION_ENCRYPTION_KEY")
    if not raw:
        from ..auth import SECRET_KEY as app_secret
        raw = "integration-tokens:" + app_secret
    key = base64.urlsafe_b64encode(hashlib.sha256(raw.encode()).digest())
    return Fernet(key)


def encrypt(value: str) -> str:
    if value is None:
        return None
    return _fernet().encrypt(value.encode()).decode()


def decrypt(value: str) -> str:
    if value is None:
        return None
    try:
        return _fernet().decrypt(value.encode()).decode()
    except InvalidToken:
        logger.warning("Could not decrypt stored integration token (key changed?)")
        return None

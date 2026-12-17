import base64
import binascii
import os
import secrets
from datetime import datetime, timezone
from uuid import UUID

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import HashVerificationError, UnknownHashError

_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        return _hasher.verify(password, stored_hash)
    except (UnknownHashError, HashVerificationError):
        return False


# Unknown accounts still incur one password verification.
DUMMY_HASH = hash_password(secrets.token_urlsafe(32))


class AuthConfigurationError(Exception):
    pass


def token_settings() -> tuple[bytes, int]:
    encoded = os.environ.get("JWT_SECRET_KEY", "")
    try:
        key = base64.b64decode(encoded + "=" * (-len(encoded) % 4), altchars=b"-_", validate=True)
    except (ValueError, binascii.Error):
        raise AuthConfigurationError("JWT_SECRET_KEY must be a valid base64url signing key") from None
    if len(key) < 32 or len(set(key)) < 8:
        raise AuthConfigurationError("JWT_SECRET_KEY is missing or does not meet the signing key policy")
    try:
        minutes = int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
    except ValueError:
        raise AuthConfigurationError("ACCESS_TOKEN_EXPIRE_MINUTES must be an integer from 1 to 60") from None
    if not 1 <= minutes <= 60:
        raise AuthConfigurationError("ACCESS_TOKEN_EXPIRE_MINUTES must be an integer from 1 to 60")
    return key, minutes * 60


def issue_access_token(user_id: UUID) -> tuple[str, int]:
    key, lifetime = token_settings()
    now = int(datetime.now(timezone.utc).timestamp())
    token = jwt.encode({"sub": str(user_id), "iat": now, "exp": now + lifetime}, key, algorithm="HS256")
    return token, lifetime


def verify_access_token(token: str) -> UUID:
    key, _ = token_settings()
    try:
        claims = jwt.decode(token, key, algorithms=["HS256"], options={"require": ["sub", "iat", "exp"]})
        return UUID(claims["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError, OverflowError):
        raise ValueError("Invalid access token") from None

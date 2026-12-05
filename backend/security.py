"""Password hashing and login tokens."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from config import ACCESS_TOKEN_EXPIRE_MINUTES, ALGORITHM, SECRET_KEY


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


# Used when the email is unknown, so a wrong email takes as long as a wrong password.
# Otherwise response time would reveal which emails have accounts.
DUMMY_HASH = hash_password("not-a-real-password-1")


def create_access_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token_full(token: str) -> tuple[int, int] | None:
    """(user id, issued-at seconds) from a valid token, or None if it is invalid or expired."""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return int(payload["sub"]), int(payload.get("iat", 0))
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        return None


def decode_access_token(token: str) -> int | None:
    """Returns the user id from a valid token, or None if it is invalid or expired."""
    decoded = decode_access_token_full(token)
    return decoded[0] if decoded else None


def new_link_token() -> tuple[str, str]:
    """(token to put in the emailed link, hash to store). The database never holds the token itself."""
    token = secrets.token_urlsafe(32)
    return token, hash_link_token(token)


def hash_link_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# ---------- recovery code (resets a forgotten password, since there is no email) ----------

_RECOVERY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I to avoid mistakes


def new_recovery_code() -> tuple[str, str]:
    """(code to show the user once, hash to store). 16 characters, about 80 bits."""
    raw = "".join(secrets.choice(_RECOVERY_ALPHABET) for _ in range(16))
    code = "-".join(raw[i : i + 4] for i in range(0, 16, 4))
    return code, hash_recovery_code(code)


def hash_recovery_code(code: str) -> str:
    cleaned = "".join(ch for ch in code.upper() if ch.isalnum())
    return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()


# Used when the username is unknown, so the check takes the same time either way.
DUMMY_RECOVERY_HASH = hash_recovery_code("NOT-A-REAL-CODE-0")

"""Signup, login, 'who am I' and password recovery with a recovery code (no email needed)."""
import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import ratelimit
from database import get_db
from models import Semester, User
from schemas import (
    LoginRequest,
    NewCodeRequest,
    RecoverRequest,
    SignupOut,
    SignupRequest,
    TokenResponse,
    UserOut,
)
from security import (
    DUMMY_HASH,
    DUMMY_RECOVERY_HASH,
    create_access_token,
    decode_access_token_full,
    hash_password,
    hash_recovery_code,
    new_recovery_code,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])
bearer_scheme = HTTPBearer(auto_error=False)

LOGIN_FAIL_LIMIT = 8  # wrong passwords per username per 15 minutes
LOGIN_FAIL_WINDOW = 15 * 60


def _utc(value: datetime) -> datetime:
    """SQLite gives back datetimes without a time zone; they are always UTC."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Use this as a dependency on any route that needs a logged-in user."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not logged in or token expired.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    decoded = decode_access_token_full(credentials.credentials)
    if decoded is None:
        raise unauthorized
    user_id, issued_at = decoded
    user = db.get(User, user_id)
    if user is None:
        raise unauthorized
    # Changing the password logs out every older session.
    if user.password_changed_at and issued_at < int(_utc(user.password_changed_at).timestamp()):
        raise unauthorized
    return user


@router.post("/signup", response_model=SignupOut, status_code=status.HTTP_201_CREATED)
def signup(body: SignupRequest, request: Request, db: Session = Depends(get_db)):
    ratelimit.hit(f"signup:{ratelimit.client_ip(request)}", limit=30, window=3600)
    taken = HTTPException(status.HTTP_409_CONFLICT, "That username is already taken. Please choose another.")
    if db.scalar(select(User).where(User.username == body.username)):
        raise taken

    code, code_hash = new_recovery_code()
    user = User(username=body.username, password_hash=hash_password(body.password), recovery_hash=code_hash)
    db.add(user)
    try:
        db.flush()
        # Every account starts with a current semester, so courses always have a place to go.
        db.add(Semester(user_id=user.id, number=1, label="", is_current=True))
        db.commit()
    except IntegrityError:
        # Two signups with the same username at the same moment: the database refuses the second.
        db.rollback()
        raise taken
    db.refresh(user)
    # The recovery code is shown once, right now. Only its hash is kept.
    return SignupOut(id=user.id, username=user.username, created_at=user.created_at, has_recovery=True, recovery_code=code)


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)):
    ip = ratelimit.client_ip(request)
    fail_key = f"login-fail:{body.username}"
    ratelimit.hit(f"login-ip:{ip}", limit=60, window=60)
    ratelimit.blocked(fail_key, LOGIN_FAIL_LIMIT, LOGIN_FAIL_WINDOW)

    user = db.scalar(select(User).where(User.username == body.username))

    # Always run one bcrypt check, and give the same error for a wrong username or a wrong
    # password, so nobody can use this route to find out which usernames exist.
    stored_hash = user.password_hash if user else DUMMY_HASH
    password_ok = verify_password(body.password, stored_hash)

    if user is None or not password_ok:
        ratelimit.record(fail_key, LOGIN_FAIL_WINDOW)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    ratelimit.clear(fail_key)
    return TokenResponse(access_token=create_access_token(user.id))


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return current_user


# ---------- forgotten password: recovery code ----------

RECOVER_FAIL_LIMIT = 5  # wrong codes per username per hour
RECOVER_FAIL_WINDOW = 3600


@router.post("/recover")
def recover_password(body: RecoverRequest, request: Request, db: Session = Depends(get_db)):
    """Sets a new password using the recovery code. Gives a fresh recovery code back (the old one is used up)."""
    ratelimit.hit(f"recover-ip:{ratelimit.client_ip(request)}", limit=20, window=3600)
    fail_key = f"recover-fail:{body.username}"
    ratelimit.blocked(fail_key, RECOVER_FAIL_LIMIT, RECOVER_FAIL_WINDOW)

    user = db.scalar(select(User).where(User.username == body.username))
    stored = user.recovery_hash if user and user.recovery_hash else DUMMY_RECOVERY_HASH
    matches = secrets.compare_digest(hash_recovery_code(body.recovery_code), stored)
    if user is None or not user.recovery_hash or not matches:
        ratelimit.record(fail_key, RECOVER_FAIL_WINDOW)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The username or recovery code is not correct.")

    code, code_hash = new_recovery_code()
    user.password_hash = hash_password(body.password)
    user.password_changed_at = datetime.now(timezone.utc)  # logs out every older session
    user.recovery_hash = code_hash
    db.commit()
    ratelimit.clear(fail_key)
    return {"detail": "Password changed. You can log in with the new password.", "recovery_code": code}


@router.post("/recovery/new")
def new_recovery_code_for_me(body: NewCodeRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Makes a new recovery code (the old one stops working). Needs the current password."""
    ratelimit.hit(f"newcode:{user.id}", limit=10, window=3600)
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "That password is not correct.")
    code, code_hash = new_recovery_code()
    user.recovery_hash = code_hash
    db.commit()
    return {"recovery_code": code}

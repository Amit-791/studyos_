"""Signup, login, 'who am I', email verification and password reset."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import ratelimit
from config import FRONTEND_URL
from database import get_db
from mailer import send_email
from models import AuthToken, Semester, User
from schemas import (
    ForgotRequest,
    LoginRequest,
    ResetRequest,
    SignupRequest,
    TokenOnly,
    TokenResponse,
    UserOut,
)
from security import (
    DUMMY_HASH,
    create_access_token,
    decode_access_token_full,
    hash_link_token,
    hash_password,
    new_link_token,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])
bearer_scheme = HTTPBearer(auto_error=False)

VERIFY_HOURS = 24
RESET_MINUTES = 60
LOGIN_FAIL_LIMIT = 8  # wrong passwords per email per 15 minutes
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


def _issue_token(db: Session, user: User, kind: str, lifetime: timedelta) -> str:
    token, token_hash = new_link_token()
    db.add(
        AuthToken(
            user_id=user.id,
            kind=kind,
            token_hash=token_hash,
            expires_at=datetime.now(timezone.utc) + lifetime,
        )
    )
    db.commit()
    return token


def send_verification_email(db: Session, user: User) -> None:
    token = _issue_token(db, user, "verify", timedelta(hours=VERIFY_HOURS))
    send_email(
        user.email,
        "Verify your StudyOS email",
        f"Hi,\n\nPlease confirm your email by opening this link (valid for {VERIFY_HOURS} hours):\n\n"
        f"{FRONTEND_URL}/verify?token={token}\n\nIf you did not create a StudyOS account, ignore this email.",
    )


def _use_token(db: Session, raw: str, kind: str) -> AuthToken:
    """Finds a valid, unused token of this kind and marks it used. One generic error for every failure."""
    bad = HTTPException(status.HTTP_400_BAD_REQUEST, "This link is invalid or has expired. Please request a new one.")
    row = db.scalar(select(AuthToken).where(AuthToken.token_hash == hash_link_token(raw), AuthToken.kind == kind))
    now = datetime.now(timezone.utc)
    if row is None or row.used_at is not None or _utc(row.expires_at) < now:
        raise bad
    row.used_at = now
    return row


@router.post("/signup", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def signup(body: SignupRequest, request: Request, db: Session = Depends(get_db)):
    ratelimit.hit(f"signup:{ratelimit.client_ip(request)}", limit=30, window=3600)
    if db.scalar(select(User).where(User.email == body.email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.")

    user = User(email=body.email, password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.flush()
        # Every account starts with a current semester, so courses always have a place to go.
        db.add(Semester(user_id=user.id, number=1, label="", is_current=True))
        db.commit()
    except IntegrityError:
        # Two signups with the same email at the same moment: the database refuses the second.
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.")
    db.refresh(user)
    send_verification_email(db, user)
    return user


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)):
    ip = ratelimit.client_ip(request)
    fail_key = f"login-fail:{body.email}"
    ratelimit.hit(f"login-ip:{ip}", limit=60, window=60)
    ratelimit.blocked(fail_key, LOGIN_FAIL_LIMIT, LOGIN_FAIL_WINDOW)

    user = db.scalar(select(User).where(User.email == body.email))

    # Always run one bcrypt check, and give the same error for a wrong email or a wrong
    # password, so nobody can use this route to find out which emails are registered.
    stored_hash = user.password_hash if user else DUMMY_HASH
    password_ok = verify_password(body.password, stored_hash)

    if user is None or not password_ok:
        ratelimit.record(fail_key, LOGIN_FAIL_WINDOW)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    ratelimit.clear(fail_key)
    return TokenResponse(access_token=create_access_token(user.id))


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return current_user


# ---------- email verification ----------

@router.post("/verify/resend")
def resend_verification(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.email_verified:
        return {"detail": "Your email is already verified."}
    ratelimit.hit(f"verify-resend:{user.id}", limit=3, window=3600)
    send_verification_email(db, user)
    return {"detail": "Verification email sent. Check your inbox."}


@router.post("/verify")
def verify_email(body: TokenOnly, db: Session = Depends(get_db)):
    row = _use_token(db, body.token, "verify")
    user = db.get(User, row.user_id)
    user.email_verified = True
    db.commit()
    return {"detail": "Email verified. Thank you!"}


# ---------- password reset ----------

@router.post("/forgot")
def forgot_password(body: ForgotRequest, request: Request, db: Session = Depends(get_db)):
    """Always answers the same way, so nobody can use it to find out which emails have accounts."""
    ratelimit.hit(f"forgot-ip:{ratelimit.client_ip(request)}", limit=20, window=3600)
    ratelimit.hit(f"forgot-email:{body.email}", limit=3, window=3600)
    user = db.scalar(select(User).where(User.email == body.email))
    if user:
        token = _issue_token(db, user, "reset", timedelta(minutes=RESET_MINUTES))
        send_email(
            user.email,
            "Reset your StudyOS password",
            f"Hi,\n\nOpen this link to choose a new password (valid for {RESET_MINUTES} minutes):\n\n"
            f"{FRONTEND_URL}/reset?token={token}\n\nIf you did not ask for this, ignore this email: your password stays the same.",
        )
    return {"detail": "If that email has an account, a reset link is on its way."}


@router.post("/reset")
def reset_password(body: ResetRequest, request: Request, db: Session = Depends(get_db)):
    ratelimit.hit(f"reset-ip:{ratelimit.client_ip(request)}", limit=20, window=3600)
    row = _use_token(db, body.token, "reset")
    user = db.get(User, row.user_id)
    user.password_hash = hash_password(body.password)
    user.password_changed_at = datetime.now(timezone.utc)
    user.email_verified = True  # they received an email at this address, which proves it
    # any other reset links still lying around stop working
    for other in db.scalars(
        select(AuthToken).where(AuthToken.user_id == user.id, AuthToken.kind == "reset", AuthToken.used_at.is_(None))
    ):
        other.used_at = datetime.now(timezone.utc)
    db.commit()
    return {"detail": "Password changed. You can log in with the new password."}

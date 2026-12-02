import re
import time
from datetime import datetime, timedelta, timezone

import mailer
import ratelimit
from database import SessionLocal
from helpers import auth_headers
from models import AuthToken

PW = "Strong#Pass1"
NEW_PW = "Another#Pass2"


def last_token(kind_word):
    """The token from the last email that mentions this link type."""
    for mail in reversed(mailer.outbox):
        m = re.search(rf"/{kind_word}\?token=([\w-]+)", mail["body"])
        if m:
            return m.group(1)
    raise AssertionError("no email with that link")


def login(client, email, password):
    return client.post("/auth/login", json={"email": email, "password": password})


# ---------- verification ----------

def test_signup_sends_verification_email_and_user_starts_unverified(client):
    h = auth_headers(client, "v@example.com")
    assert client.get("/auth/me", headers=h).json()["email_verified"] is False
    assert any(m["to"] == "v@example.com" and "/verify?token=" in m["body"] for m in mailer.outbox)


def test_verify_link_works_once(client):
    h = auth_headers(client, "v@example.com")
    token = last_token("verify")
    assert client.post("/auth/verify", json={"token": token}).status_code == 200
    assert client.get("/auth/me", headers=h).json()["email_verified"] is True
    assert client.post("/auth/verify", json={"token": token}).status_code == 400


def test_bad_and_expired_verify_tokens_are_refused(client):
    auth_headers(client, "v@example.com")
    assert client.post("/auth/verify", json={"token": "x" * 40}).status_code == 400
    token = last_token("verify")
    with SessionLocal() as db:
        row = db.query(AuthToken).one()
        row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    assert client.post("/auth/verify", json={"token": token}).status_code == 400


def test_resend_verification_and_limit(client):
    h = auth_headers(client, "v@example.com")
    for _ in range(3):
        assert client.post("/auth/verify/resend", headers=h).status_code == 200
    assert client.post("/auth/verify/resend", headers=h).status_code == 429


def test_token_is_stored_hashed(client):
    auth_headers(client, "v@example.com")
    token = last_token("verify")
    with SessionLocal() as db:
        assert db.query(AuthToken).one().token_hash != token


# ---------- forgot / reset ----------

def test_forgot_gives_same_answer_for_known_and_unknown_email(client):
    auth_headers(client, "a@example.com")
    known = client.post("/auth/forgot", json={"email": "a@example.com"})
    unknown = client.post("/auth/forgot", json={"email": "nobody@example.com"})
    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()
    assert not any(m["to"] == "nobody@example.com" for m in mailer.outbox)


def test_full_reset_flow(client):
    auth_headers(client, "a@example.com")
    client.post("/auth/forgot", json={"email": "a@example.com"})
    token = last_token("reset")
    res = client.post("/auth/reset", json={"token": token, "password": NEW_PW})
    assert res.status_code == 200
    assert login(client, "a@example.com", PW).status_code == 401
    assert login(client, "a@example.com", NEW_PW).status_code == 200
    # the link only works once
    assert client.post("/auth/reset", json={"token": token, "password": "Third#Pass3"}).status_code == 400


def test_reset_enforces_password_rules(client):
    auth_headers(client, "a@example.com")
    client.post("/auth/forgot", json={"email": "a@example.com"})
    token = last_token("reset")
    assert client.post("/auth/reset", json={"token": token, "password": "short"}).status_code == 422
    assert client.post("/auth/reset", json={"token": token, "password": "onlyletters"}).status_code == 422
    # a refused password does not use up the link
    assert client.post("/auth/reset", json={"token": token, "password": NEW_PW}).status_code == 200


def test_reset_logs_out_old_sessions(client):
    old = auth_headers(client, "a@example.com")
    assert client.get("/auth/me", headers=old).status_code == 200
    time.sleep(1.1)  # login tokens carry whole seconds
    client.post("/auth/forgot", json={"email": "a@example.com"})
    client.post("/auth/reset", json={"token": last_token("reset"), "password": NEW_PW})
    assert client.get("/auth/me", headers=old).status_code == 401
    fresh = login(client, "a@example.com", NEW_PW).json()["access_token"]
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {fresh}"}).status_code == 200


def test_newer_reset_link_replaces_older_ones(client):
    auth_headers(client, "a@example.com")
    client.post("/auth/forgot", json={"email": "a@example.com"})
    first = last_token("reset")
    client.post("/auth/forgot", json={"email": "a@example.com"})
    second = last_token("reset")
    assert client.post("/auth/reset", json={"token": second, "password": NEW_PW}).status_code == 200
    assert client.post("/auth/reset", json={"token": first, "password": "Third#Pass3"}).status_code == 400


def test_verify_token_cannot_reset_a_password(client):
    auth_headers(client, "a@example.com")
    token = last_token("verify")
    assert client.post("/auth/reset", json={"token": token, "password": NEW_PW}).status_code == 400


def test_forgot_is_rate_limited_per_email(client):
    for _ in range(3):
        assert client.post("/auth/forgot", json={"email": "a@example.com"}).status_code == 200
    assert client.post("/auth/forgot", json={"email": "a@example.com"}).status_code == 429


# ---------- login limits ----------

def test_repeated_wrong_passwords_lock_the_email_for_a_while(client):
    auth_headers(client, "a@example.com")
    for _ in range(8):
        assert login(client, "a@example.com", "Wrong#Pass9").status_code == 401
    blocked = login(client, "a@example.com", PW)  # even the right password is refused now
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers


def test_successful_login_clears_the_failure_count(client):
    auth_headers(client, "a@example.com")
    for _ in range(5):
        login(client, "a@example.com", "Wrong#Pass9")
    assert login(client, "a@example.com", PW).status_code == 200
    for _ in range(5):
        assert login(client, "a@example.com", "Wrong#Pass9").status_code == 401


def test_other_emails_are_not_affected_by_a_lockout(client):
    auth_headers(client, "a@example.com")
    auth_headers(client, "b@example.com")
    for _ in range(8):
        login(client, "a@example.com", "Wrong#Pass9")
    assert login(client, "b@example.com", PW).status_code == 200


def test_limiter_unit():
    ratelimit.reset()
    for _ in range(3):
        ratelimit.hit("k", 3, 60)
    try:
        ratelimit.hit("k", 3, 60)
        raise AssertionError("should have been refused")
    except Exception as err:
        assert getattr(err, "status_code", None) == 429

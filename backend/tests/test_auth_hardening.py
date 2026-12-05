import time

import ratelimit
from database import SessionLocal
from helpers import auth_headers
from models import User
from security import hash_recovery_code, new_recovery_code

PW = "Strong#Pass1"
NEW_PW = "Another#Pass2"


def login(client, username, password):
    return client.post("/auth/login", json={"username": username, "password": password})


def make_user(client, username="amit"):
    """Signs up and returns (headers, recovery code)."""
    res = client.post("/auth/signup", json={"username": username, "password": PW})
    assert res.status_code == 201
    token = login(client, username, PW).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, res.json()["recovery_code"]


def recover(client, username, code, password=NEW_PW):
    return client.post("/auth/recover", json={"username": username, "recovery_code": code, "password": password})


# ---------- recovery code ----------

def test_recovery_code_format_and_hash():
    code, stored = new_recovery_code()
    assert len(code) == 19 and code.count("-") == 3
    assert stored == hash_recovery_code(code)
    # lower case, spaces and dashes do not matter when typing it in
    assert hash_recovery_code(code.lower().replace("-", " ")) == stored
    assert new_recovery_code()[0] != code


def test_code_is_stored_only_as_a_hash(client):
    _, code = make_user(client)
    with SessionLocal() as db:
        user = db.query(User).one()
    assert code not in (user.recovery_hash or "")
    assert user.recovery_hash == hash_recovery_code(code)


def test_full_recovery_flow(client):
    _, code = make_user(client, "amit")
    res = recover(client, "amit", code)
    assert res.status_code == 200
    new_code = res.json()["recovery_code"]
    assert new_code != code
    assert login(client, "amit", PW).status_code == 401
    assert login(client, "amit", NEW_PW).status_code == 200
    # the code is used up
    assert recover(client, "amit", code, "Third#Pass3").status_code == 400
    # the new one works
    assert recover(client, "amit", new_code, "Third#Pass3").status_code == 200


def test_recovery_code_typed_loosely_still_works(client):
    _, code = make_user(client)
    assert recover(client, "AMIT", code.lower().replace("-", " ")).status_code == 200


def test_wrong_code_and_unknown_user_give_the_same_answer(client):
    make_user(client, "amit")
    wrong = recover(client, "amit", "AAAA-BBBB-CCCC-DDDD")
    unknown = recover(client, "nobody", "AAAA-BBBB-CCCC-DDDD")
    assert wrong.status_code == unknown.status_code == 400
    assert wrong.json() == unknown.json()


def test_recovery_enforces_password_rules_without_using_the_code(client):
    _, code = make_user(client)
    assert recover(client, "amit", code, "short").status_code == 422
    assert recover(client, "amit", code, "onlyletters").status_code == 422
    assert recover(client, "amit", code).status_code == 200


def test_recovery_logs_out_old_sessions(client):
    old, code = make_user(client)
    assert client.get("/auth/me", headers=old).status_code == 200
    time.sleep(1.1)  # login tokens carry whole seconds
    recover(client, "amit", code)
    assert client.get("/auth/me", headers=old).status_code == 401
    fresh = login(client, "amit", NEW_PW).json()["access_token"]
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {fresh}"}).status_code == 200


def test_guessing_codes_is_blocked_after_five_tries(client):
    _, code = make_user(client)
    for _ in range(5):
        assert recover(client, "amit", "AAAA-BBBB-CCCC-DDDD").status_code == 400
    blocked = recover(client, "amit", code)  # even the right code is refused for a while
    assert blocked.status_code == 429


def test_account_without_a_code_cannot_be_recovered(client):
    make_user(client)
    with SessionLocal() as db:
        db.query(User).one().recovery_hash = None
        db.commit()
    assert recover(client, "amit", "AAAA-BBBB-CCCC-DDDD").status_code == 400


def test_new_code_needs_the_password_and_replaces_the_old_code(client):
    h, old_code = make_user(client)
    assert client.post("/auth/recovery/new", json={"password": "Wrong#Pass9"}, headers=h).status_code == 403
    res = client.post("/auth/recovery/new", json={"password": PW}, headers=h)
    assert res.status_code == 200
    new_code = res.json()["recovery_code"]
    assert new_code != old_code
    assert recover(client, "amit", old_code).status_code == 400
    assert recover(client, "amit", new_code).status_code == 200


def test_old_account_gets_a_code_later(client):
    h, _ = make_user(client)
    with SessionLocal() as db:
        db.query(User).one().recovery_hash = None
        db.commit()
    assert client.get("/auth/me", headers=h).json()["has_recovery"] is False
    assert client.post("/auth/recovery/new", json={"password": PW}, headers=h).status_code == 200
    assert client.get("/auth/me", headers=h).json()["has_recovery"] is True


def test_email_routes_are_gone(client):
    for path in ["/auth/forgot", "/auth/reset", "/auth/verify", "/auth/verify/resend"]:
        assert client.post(path, json={}).status_code in (404, 405)


# ---------- login limits ----------

def test_repeated_wrong_passwords_lock_the_username_for_a_while(client):
    auth_headers(client, "a@example.com")
    for _ in range(8):
        assert login(client, "a_u", PW + "x").status_code in (401,)
    blocked = login(client, "a_u", PW)  # even the right password is refused now
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers


def test_successful_login_clears_the_failure_count(client):
    auth_headers(client, "a@example.com")
    for _ in range(5):
        login(client, "a_u", "Wrong#Pass9")
    assert login(client, "a_u", PW).status_code == 200
    for _ in range(5):
        assert login(client, "a_u", "Wrong#Pass9").status_code == 401


def test_other_usernames_are_not_affected_by_a_lockout(client):
    auth_headers(client, "a@example.com")
    auth_headers(client, "b@example.com")
    for _ in range(8):
        login(client, "a_u", "Wrong#Pass9")
    assert login(client, "b_u", PW).status_code == 200


def test_signup_is_rate_limited_per_address(client):
    for i in range(30):
        assert client.post("/auth/signup", json={"username": f"user{i:03d}", "password": PW}).status_code == 201
    assert client.post("/auth/signup", json={"username": "onetoomany", "password": PW}).status_code == 429


def test_limiter_unit():
    ratelimit.reset()
    for _ in range(3):
        ratelimit.hit("k", 3, 60)
    try:
        ratelimit.hit("k", 3, 60)
        raise AssertionError("should have been refused")
    except Exception as err:
        assert getattr(err, "status_code", None) == 429

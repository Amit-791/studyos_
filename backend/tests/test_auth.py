import jwt

from config import ALGORITHM, SECRET_KEY

USERNAME = "amit_k"
PASSWORD = "Strong#Pass1"


def signup(client, username=USERNAME, password=PASSWORD):
    return client.post("/auth/signup", json={"username": username, "password": password})


def login(client, username=USERNAME, password=PASSWORD):
    return client.post("/auth/login", json={"username": username, "password": password})


def test_signup_creates_user_without_exposing_password(client):
    response = signup(client)
    assert response.status_code == 201
    body = response.json()
    assert body["username"] == USERNAME
    assert "password" not in body and "password_hash" not in body
    assert "recovery_hash" not in body and "email" not in body


def test_signup_shows_a_recovery_code_once(client):
    code = signup(client).json()["recovery_code"]
    assert len(code.replace("-", "")) == 16
    token = login(client).json()["access_token"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).json()
    assert me["has_recovery"] is True
    assert "recovery_code" not in me


def test_password_is_stored_hashed(client):
    from database import SessionLocal
    from models import User

    signup(client)
    with SessionLocal() as db:
        user = db.query(User).one()
    assert user.password_hash != PASSWORD
    assert user.password_hash.startswith("$2")  # bcrypt hash


def test_duplicate_username_is_rejected_even_with_different_case(client):
    assert signup(client).status_code == 201
    assert signup(client, username="AMIT_K").status_code == 409


def test_weak_or_invalid_signup_is_rejected(client):
    assert signup(client, password="short1").status_code == 422
    assert signup(client, password="onlyletters").status_code == 422
    assert signup(client, password="12345678").status_code == 422
    assert signup(client, password="a1" * 40).status_code == 422  # over 72 bytes
    for bad in ["ab", "x" * 21, "has space", "bad@name", "_lead", ".lead", "héllo", ""]:
        assert signup(client, username=bad).status_code == 422, bad


def test_good_usernames_are_accepted(client):
    for name in ["abc", "b25ee1006", "a.b_c", "x" * 20]:
        assert signup(client, username=name).status_code == 201, name


def test_login_returns_working_token(client):
    signup(client)
    response = login(client)
    assert response.status_code == 200
    token = response.json()["access_token"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["username"] == USERNAME


def test_login_is_case_insensitive_on_username(client):
    signup(client)
    assert login(client, username="Amit_K").status_code == 200


def test_wrong_password_and_unknown_username_give_the_same_error(client):
    signup(client)
    wrong_password = login(client, password="Wrong#Pass9")
    unknown = login(client, username="nobody")
    assert wrong_password.status_code == unknown.status_code == 401
    assert wrong_password.json() == unknown.json()


def test_protected_route_needs_a_valid_token(client):
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_token_signed_with_another_key_is_rejected(client):
    signup(client)
    forged = jwt.encode({"sub": "1"}, "some-other-secret-that-is-also-long-enough-123", algorithm=ALGORITHM)
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {forged}"})
    assert response.status_code == 401


def test_expired_token_is_rejected(client):
    from datetime import datetime, timedelta, timezone

    signup(client)
    expired = jwt.encode(
        {"sub": "1", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert response.status_code == 401


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}

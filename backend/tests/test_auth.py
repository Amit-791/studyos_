import jwt

from config import ALGORITHM, SECRET_KEY

EMAIL = "amit@example.com"
PASSWORD = "Strong#Pass1"


def signup(client, email=EMAIL, password=PASSWORD):
    return client.post("/auth/signup", json={"email": email, "password": password})


def login(client, email=EMAIL, password=PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})


def test_signup_creates_user_without_exposing_password(client):
    response = signup(client)
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == EMAIL
    assert "password" not in body and "password_hash" not in body


def test_password_is_stored_hashed(client):
    from database import SessionLocal
    from models import User

    signup(client)
    with SessionLocal() as db:
        user = db.query(User).one()
    assert user.password_hash != PASSWORD
    assert user.password_hash.startswith("$2")  # bcrypt hash


def test_duplicate_email_is_rejected_even_with_different_case(client):
    assert signup(client).status_code == 201
    assert signup(client, email="AMIT@Example.com").status_code == 409


def test_weak_or_invalid_signup_is_rejected(client):
    assert signup(client, password="short1").status_code == 422
    assert signup(client, password="onlyletters").status_code == 422
    assert signup(client, password="12345678").status_code == 422
    assert signup(client, password="a1" * 40).status_code == 422  # over 72 bytes
    assert signup(client, email="not-an-email").status_code == 422


def test_login_returns_working_token(client):
    signup(client)
    response = login(client)
    assert response.status_code == 200
    token = response.json()["access_token"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == EMAIL


def test_login_is_case_insensitive_on_email(client):
    signup(client)
    assert login(client, email="Amit@EXAMPLE.com").status_code == 200


def test_wrong_password_and_unknown_email_give_the_same_error(client):
    signup(client)
    wrong_password = login(client, password="Wrong#Pass9")
    unknown_email = login(client, email="nobody@example.com")
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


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

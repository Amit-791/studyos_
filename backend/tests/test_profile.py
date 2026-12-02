from helpers import auth_headers


def test_profile_needs_login(client):
    assert client.get("/profile").status_code == 401
    assert client.patch("/profile", json={"branch": "EE"}).status_code == 401


def test_new_account_has_the_default_institute_and_no_branch(client):
    headers = auth_headers(client)
    assert client.get("/profile", headers=headers).json() == {"institute": "IIT Jodhpur", "branch": None, "daily_hours": 4.0}


def test_set_branch_and_institute(client):
    headers = auth_headers(client)
    saved = client.patch("/profile", json={"branch": "  Electrical Engineering "}, headers=headers).json()
    assert saved == {"institute": "IIT Jodhpur", "branch": "Electrical Engineering", "daily_hours": 4.0}
    again = client.patch("/profile", json={"institute": "IIT Delhi"}, headers=headers).json()
    assert again == {"institute": "IIT Delhi", "branch": "Electrical Engineering", "daily_hours": 4.0}   # the branch is kept
    assert client.get("/profile", headers=headers).json() == again


def test_blank_values_are_rejected(client):
    headers = auth_headers(client)
    assert client.patch("/profile", json={"branch": "   "}, headers=headers).status_code == 422
    assert client.patch("/profile", json={"institute": ""}, headers=headers).status_code == 422
    assert client.patch("/profile", json={"branch": "x" * 101}, headers=headers).status_code == 422


def test_each_user_has_their_own_profile(client):
    amit = auth_headers(client, "amit@example.com")
    friend = auth_headers(client, "friend@example.com")
    client.patch("/profile", json={"branch": "EE"}, headers=amit)
    assert client.get("/profile", headers=friend).json()["branch"] is None

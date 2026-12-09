from datetime import datetime, timedelta, timezone

import jwt

from app.auth import SECRET_KEY

PASSWORD = "StrongPass123!"


def register(client, email="alex@example.test", password=PASSWORD):
    return client.post(
        "/register",
        json={
            "name": "Alex Example",
            "email": email,
            "password": password,
        },
    )


def login(client, email="alex@example.test", password=PASSWORD):
    return client.post(
        "/token",
        data={"username": email, "password": password},
    )


def test_password_policy_rejects_short_and_common_passwords(client):
    short = register(client, password="Short1!")
    assert short.status_code == 422

    common = register(client, password="password1234")
    assert common.status_code == 422

    accepted = register(client, password="LongerPass123!")
    assert accepted.status_code == 201


def test_login_rate_limit_blocks_repeated_failures(client):
    assert register(client).status_code == 201

    for _ in range(5):
        response = login(client, password="WrongPassword123!")
        assert response.status_code == 401

    blocked = login(client, password="WrongPassword123!")
    assert blocked.status_code == 429
    assert "retry-after" in blocked.headers

    # A correct password is also blocked while the email is limited.
    blocked_correct = login(client)
    assert blocked_correct.status_code == 429


def test_successful_login_resets_email_failure_counter(client):
    assert register(client).status_code == 201

    for _ in range(4):
        assert login(client, password="WrongPassword123!").status_code == 401

    assert login(client).status_code == 200

    for _ in range(4):
        assert login(client, password="WrongPassword123!").status_code == 401

    assert login(client).status_code == 200


def test_tampered_and_expired_jwts_are_rejected(client):
    registered = register(client)
    assert registered.status_code == 201
    user_id = registered.json()["id"]

    valid = login(client)
    assert valid.status_code == 200
    token = valid.json()["access_token"]

    tampered = client.get(
        "/tickets",
        headers={"Authorization": f"Bearer {token}x"},
    )
    assert tampered.status_code == 401

    expired_token = jwt.encode(
        {
            "sub": str(user_id),
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        SECRET_KEY,
        algorithm="HS256",
    )
    expired = client.get(
        "/tickets",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert expired.status_code == 401

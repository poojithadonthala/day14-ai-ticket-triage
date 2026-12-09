def register(client, email="alex@example.test", name="Alex Example"):
    response = client.post(
        "/register",
        json={
            "name": name,
            "email": email,
            "password": "StrongPass123!",
        },
    )
    assert response.status_code == 201
    assert "password_hash" not in response.json()
    return response.json()


def login(client, email="alex@example.test"):
    response = client.post(
        "/token",
        data={
            "username": email,
            "password": "StrongPass123!",
        },
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_ticket(client, headers, **overrides):
    payload = {
        "title": "Printer is offline",
        "description": "Office printer cannot connect.",
        "status": "Open",
        "priority": "High",
    }
    payload.update(overrides)

    response = client.post("/tickets", json=payload, headers=headers)
    assert response.status_code == 201
    return response.json()


def test_health_and_openapi(client):
    assert client.get("/health").json() == {"status": "healthy"}

    schema = client.get("/openapi.json").json()
    assert "/tickets" in schema["paths"]
    assert "/token" in schema["paths"]
    assert "/register" in schema["paths"]


def test_registration_and_password_login(client):
    user = register(client)

    assert user["email"] == "alex@example.test"

    headers = login(client)
    response = client.get("/tickets", headers=headers)

    assert response.status_code == 200
    assert response.json() == []


def test_duplicate_registration_returns_conflict(client):
    register(client)

    response = client.post(
        "/register",
        json={
            "name": "Alex Again",
            "email": "alex@example.test",
            "password": "StrongPass123!",
        },
    )

    assert response.status_code == 409


def test_invalid_login_returns_401(client):
    register(client)

    response = client.post(
        "/token",
        data={
            "username": "alex@example.test",
            "password": "WrongPassword123!",
        },
    )

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_ticket_routes_require_authentication(client):
    response = client.get("/tickets")
    assert response.status_code == 401

    response = client.post(
        "/tickets",
        json={"title": "Test ticket", "description": ""},
    )
    assert response.status_code == 401


def test_user_can_create_read_update_and_delete_own_ticket(client):
    register(client)
    headers = login(client)

    ticket = create_ticket(client, headers)

    assert ticket["user_id"] == 1

    fetched = client.get(
        f"/tickets/{ticket['id']}",
        headers=headers,
    )
    assert fetched.status_code == 200

    patched = client.patch(
        f"/tickets/{ticket['id']}",
        json={"status": "In Progress"},
        headers=headers,
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "In Progress"

    replaced = client.put(
        f"/tickets/{ticket['id']}",
        json={
            "title": "Updated ticket",
            "description": "Replacement description",
            "status": "Closed",
            "priority": "Low",
        },
        headers=headers,
    )
    assert replaced.status_code == 200
    assert replaced.json()["title"] == "Updated ticket"

    deleted = client.delete(
        f"/tickets/{ticket['id']}",
        headers=headers,
    )
    assert deleted.status_code == 204


def test_user_cannot_edit_another_users_ticket(client):
    register(client, "alex@example.test", "Alex")
    alex_headers = login(client, "alex@example.test")
    ticket = create_ticket(client, alex_headers)

    register(client, "sam@example.test", "Sam")
    sam_headers = login(client, "sam@example.test")

    response = client.patch(
        f"/tickets/{ticket['id']}",
        json={"status": "Closed"},
        headers=sam_headers,
    )

    assert response.status_code == 403


def test_user_cannot_read_another_users_ticket_or_comments(client):
    register(client, "alex@example.test", "Alex")
    alex_headers = login(client, "alex@example.test")
    ticket = create_ticket(client, alex_headers)

    register(client, "sam@example.test", "Sam")
    sam_headers = login(client, "sam@example.test")

    response = client.get(
        f"/tickets/{ticket['id']}",
        headers=sam_headers,
    )
    assert response.status_code == 403

    response = client.get(
        f"/tickets/{ticket['id']}/comments",
        headers=sam_headers,
    )
    assert response.status_code == 403


def test_comments_use_authenticated_user_as_author(client):
    register(client)
    headers = login(client)
    ticket = create_ticket(client, headers)

    response = client.post(
        f"/tickets/{ticket['id']}/comments",
        json={"content": "I am investigating this issue."},
        headers=headers,
    )

    assert response.status_code == 201
    assert response.json()["ticket_id"] == ticket["id"]
    assert response.json()["user_id"] == ticket["user_id"]


def test_ticket_filtering_and_pagination_are_user_scoped(client):
    register(client)
    headers = login(client)

    create_ticket(client, headers, title="High open", priority="High")
    create_ticket(
        client,
        headers,
        title="Low closed",
        priority="Low",
        status="Closed",
    )
    create_ticket(client, headers, title="Medium open", priority="Medium")

    filtered = client.get(
        "/tickets",
        params={"status": "Open", "priority": "High"},
        headers=headers,
    )
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1
    assert filtered.json()[0]["title"] == "High open"

    page = client.get(
        "/tickets",
        params={"skip": 1, "limit": 1},
        headers=headers,
    )
    assert page.status_code == 200
    assert len(page.json()) == 1


def test_invalid_ticket_status_is_rejected(client):
    register(client)
    headers = login(client)

    response = client.get(
        "/tickets",
        params={"status": "Unknown"},
        headers=headers,
    )
    assert response.status_code == 422

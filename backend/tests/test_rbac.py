import pytest
from sqlalchemy import select

from app.models import User, UserRole

PASSWORD = "StrongPass123!"


def register(client, email, name="Example User"):
    response = client.post(
        "/register",
        json={
            "name": name,
            "email": email,
            "password": PASSWORD,
        },
    )
    assert response.status_code == 201
    return response.json()


def login(client, email):
    response = client.post(
        "/token",
        data={"username": email, "password": PASSWORD},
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


def promote_to_agent(db_session_factory, email):
    with db_session_factory() as db:
        user = db.scalar(select(User).where(User.email == email))
        assert user is not None
        user.role = UserRole.AGENT
        db.commit()


def test_employee_ticket_list_is_scoped_to_own_tickets(client):
    alex = register(client, "alex@example.test", "Alex")
    alex_headers = login(client, "alex@example.test")
    alex_ticket = create_ticket(client, alex_headers)

    sam = register(client, "sam@example.test", "Sam")
    sam_headers = login(client, "sam@example.test")
    sam_ticket = create_ticket(client, sam_headers)

    alex_tickets = client.get("/tickets", headers=alex_headers).json()
    sam_tickets = client.get("/tickets", headers=sam_headers).json()

    assert [ticket["id"] for ticket in alex_tickets] == [alex_ticket["id"]]
    assert [ticket["id"] for ticket in sam_tickets] == [sam_ticket["id"]]
    assert alex_ticket["user_id"] == alex["id"]
    assert sam_ticket["user_id"] == sam["id"]


def test_employee_can_manage_comments_on_own_ticket(client):
    register(client, "alex@example.test", "Alex")
    alex_headers = login(client, "alex@example.test")
    ticket = create_ticket(client, alex_headers)
    comments_url = f"/tickets/{ticket['id']}/comments"

    created = client.post(
        comments_url,
        headers=alex_headers,
        json={"content": "Owner comment"},
    )
    assert created.status_code == 201

    listed = client.get(comments_url, headers=alex_headers)
    assert listed.status_code == 200
    assert [comment["content"] for comment in listed.json()] == ["Owner comment"]


def test_employee_cannot_access_another_users_ticket_or_comments(client):
    alex = register(client, "alex@example.test", "Alex")
    alex_headers = login(client, "alex@example.test")
    ticket = create_ticket(client, alex_headers)

    register(client, "sam@example.test", "Sam")
    sam_headers = login(client, "sam@example.test")

    ticket_url = f"/tickets/{ticket['id']}"
    comments_url = f"{ticket_url}/comments"

    assert client.get(ticket_url, headers=sam_headers).status_code == 403
    assert (
        client.put(
            ticket_url,
            headers=sam_headers,
            json={
                "title": "Hijacked",
                "description": "No access",
                "status": "Closed",
                "priority": "Low",
            },
        ).status_code
        == 403
    )
    assert (
        client.patch(
            ticket_url,
            headers=sam_headers,
            json={"status": "Closed"},
        ).status_code
        == 403
    )
    assert client.get(comments_url, headers=sam_headers).status_code == 403
    assert (
        client.post(
            comments_url,
            headers=sam_headers,
            json={"content": "Unauthorized comment"},
        ).status_code
        == 403
    )
    assert client.delete(ticket_url, headers=sam_headers).status_code == 403

    # The denied delete must not have removed the owner's ticket.
    assert client.get(ticket_url, headers=alex_headers).status_code == 200


def test_agent_can_access_all_tickets_and_comments(client, db_session_factory):
    employee = register(client, "employee@example.test", "Employee")
    employee_headers = login(client, "employee@example.test")
    employee_ticket = create_ticket(client, employee_headers)

    agent = register(client, "agent@example.test", "Agent")
    promote_to_agent(db_session_factory, "agent@example.test")
    agent_headers = login(client, "agent@example.test")

    list_response = client.get("/tickets", headers=agent_headers)
    assert list_response.status_code == 200
    assert employee_ticket["id"] in [ticket["id"] for ticket in list_response.json()]

    ticket_url = f"/tickets/{employee_ticket['id']}"
    comments_url = f"{ticket_url}/comments"

    assert client.get(ticket_url, headers=agent_headers).status_code == 200

    comment = client.post(
        comments_url,
        headers=agent_headers,
        json={"content": "Agent investigating."},
    )
    assert comment.status_code == 201
    assert comment.json()["ticket_id"] == employee_ticket["id"]
    assert comment.json()["user_id"] == agent["id"]

    assert client.get(comments_url, headers=agent_headers).status_code == 200

    patched = client.patch(
        ticket_url,
        headers=agent_headers,
        json={"status": "In Progress"},
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "In Progress"

    replaced = client.put(
        ticket_url,
        headers=agent_headers,
        json={
            "title": "Agent updated ticket",
            "description": "Agent has full access.",
            "status": "Closed",
            "priority": "Low",
        },
    )
    assert replaced.status_code == 200
    assert replaced.json()["user_id"] == employee["id"]

    agent_ticket = create_ticket(client, agent_headers, title="Agent-created ticket")
    assert agent_ticket["user_id"] == agent["id"]

    assert client.delete(ticket_url, headers=agent_headers).status_code == 204
    assert client.get(ticket_url, headers=agent_headers).status_code == 404


def test_registration_cannot_assign_agent_role(client, db_session_factory):
    victim = register(client, "victim@example.test", "Victim")
    victim_headers = login(client, "victim@example.test")
    victim_ticket = create_ticket(client, victim_headers)

    response = client.post(
        "/register",
        json={
            "name": "Attacker",
            "email": "attacker@example.test",
            "password": PASSWORD,
            "role": "agent",
        },
    )
    assert response.status_code == 201

    with db_session_factory() as db:
        attacker = db.scalar(select(User).where(User.email == "attacker@example.test"))
        assert attacker is not None
        assert attacker.role == UserRole.EMPLOYEE
        attacker_id = attacker.id

    attacker_headers = login(client, "attacker@example.test")
    response = client.get(
        f"/tickets/{victim_ticket['id']}",
        headers=attacker_headers,
    )
    assert response.status_code == 403
    assert victim["id"] != attacker_id


def test_user_id_manipulation_does_not_change_ticket_or_comment_owner(client):
    alex = register(client, "alex@example.test", "Alex")
    alex_headers = login(client, "alex@example.test")
    sam = register(client, "sam@example.test", "Sam")

    ticket = create_ticket(client, alex_headers, user_id=sam["id"])
    assert ticket["user_id"] == alex["id"]

    ticket_url = f"/tickets/{ticket['id']}"
    comments_url = f"{ticket_url}/comments"

    patched = client.patch(
        ticket_url,
        headers=alex_headers,
        json={"user_id": sam["id"], "title": "Still Alex's ticket"},
    )
    assert patched.status_code == 200
    assert patched.json()["user_id"] == alex["id"]

    replaced = client.put(
        ticket_url,
        headers=alex_headers,
        json={
            "title": "Still Alex's ticket",
            "description": "Ownership did not change.",
            "status": "Open",
            "priority": "Medium",
            "user_id": sam["id"],
        },
    )
    assert replaced.status_code == 200
    assert replaced.json()["user_id"] == alex["id"]

    comment = client.post(
        comments_url,
        headers=alex_headers,
        json={"content": "Alex's comment", "user_id": sam["id"]},
    )
    assert comment.status_code == 201
    assert comment.json()["user_id"] == alex["id"]

    sam_headers = login(client, "sam@example.test")
    assert client.get(ticket_url, headers=sam_headers).status_code == 403


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("get", "/tickets", None),
        ("post", "/tickets", {"title": "No auth"}),
        ("get", "/tickets/1", None),
        (
            "put",
            "/tickets/1",
            {
                "title": "No auth",
                "description": "",
                "status": "Open",
                "priority": "Medium",
            },
        ),
        ("patch", "/tickets/1", {"status": "Closed"}),
        ("delete", "/tickets/1", None),
        ("get", "/tickets/1/comments", None),
        ("post", "/tickets/1/comments", {"content": "No auth"}),
    ],
)
def test_protected_endpoints_require_authentication(client, method, path, payload):
    response = client.request(method, path, json=payload)
    assert response.status_code == 401


def test_agent_missing_ticket_returns_404(client, db_session_factory):
    register(client, "agent@example.test", "Agent")
    promote_to_agent(db_session_factory, "agent@example.test")
    agent_headers = login(client, "agent@example.test")

    response = client.get("/tickets/999999", headers=agent_headers)
    assert response.status_code == 404


def test_get_users_remains_public_for_day11_frontend(client):
    register(client, "alex@example.test", "Alex")

    response = client.get("/users")
    assert response.status_code == 200

    users = response.json()
    assert users
    assert {"id", "name", "email"} <= set(users[0])
    assert "password_hash" not in users[0]

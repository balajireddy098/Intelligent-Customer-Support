from fastapi.testclient import TestClient

import database
from api import app
from auth import authenticate_user
from seed_database import seed_database


def isolated_database(tmp_path, monkeypatch):
    db_path = tmp_path / "support-test.db"
    monkeypatch.setattr(database, "DB_PATH", db_path)
    seed_database()
    return db_path


def login(client, email, password):
    response = client.post(
        "/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def auth_header(token):
    return {"Authorization": f"Bearer {token}"}


def test_public_registration_creates_customer_only(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)

    with TestClient(app) as client:
        response = client.post(
            "/auth/register",
            json={
                "email": "new.customer@example.com",
                "password": "NewCustomer1!",
                "display_name": "New Customer",
            },
        )

    assert response.status_code == 201
    body = response.json()
    assert body["user"]["role"] == "CUSTOMER"
    assert body["user"]["customer_id"].startswith("CUST")
    assert "password" not in body
    assert "password_hash" not in body


def test_login_rejects_invalid_password(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)

    with TestClient(app) as client:
        response = client.post(
            "/auth/login",
            json={
                "email": "customer1@example.com",
                "password": "WrongPassword1!",
            },
        )

    assert response.status_code == 401
    assert "password_hash" not in response.text


def test_synthetic_customer_login(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)

    with TestClient(app) as client:
        token = login(client, "customer1@example.com", "Customer1!")
        response = client.get(
            "/auth/me",
            headers=auth_header(token),
        )

    assert response.status_code == 200
    assert response.json()["user"]["customer_id"] == "CUST1001"


def test_customer_orders_are_owned_by_authenticated_customer(
    tmp_path,
    monkeypatch,
):
    isolated_database(tmp_path, monkeypatch)

    with TestClient(app) as client:
        token = login(client, "customer1@example.com", "Customer1!")
        response = client.get(
            "/orders",
            headers=auth_header(token),
        )

    assert response.status_code == 200
    assert {order["order_id"] for order in response.json()["orders"]} == {
        "ORD1001",
        "ORD1005",
    }


def test_ticket_create_derives_customer_identity_without_llm(
    tmp_path,
    monkeypatch,
):
    isolated_database(tmp_path, monkeypatch)
    monkeypatch.setattr(
        "api.submit_ticket",
        lambda customer_id, message, channel="Web", subject=None: {
            "ticket_id": 501,
            "customer_id": customer_id,
            "status": "OPEN",
        },
    )

    with TestClient(app) as client:
        token = login(client, "customer1@example.com", "Customer1!")
        response = client.post(
            "/tickets",
            headers=auth_header(token),
            json={"message": "Where is my order?", "channel": "Web"},
        )

    assert response.status_code == 201
    assert response.json()["customer_id"] == "CUST1001"


def test_email_ticket_persists_subject_and_channel(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)
    monkeypatch.setattr(
        "customer_support_service.schedule_ticket_processing",
        lambda *args: True,
    )

    with TestClient(app) as client:
        token = login(client, "customer1@example.com", "Customer1!")
        response = client.post(
            "/tickets",
            headers=auth_header(token),
            json={
                "message": "My laptop delivery is delayed.",
                "channel": "Email",
                "subject": "Laptop delivery update",
            },
        )

    assert response.status_code == 201
    with database.get_connection() as connection:
        row = connection.execute(
            """
            SELECT channel, email_subject, message
            FROM tickets
            WHERE ticket_id = ?
            """,
            (response.json()["ticket_id"],),
        ).fetchone()
    assert row["channel"] == "Email"
    assert row["email_subject"] == "Laptop delivery update"
    assert row["message"] == "My laptop delivery is delayed."


def test_email_ticket_requires_subject(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)

    with TestClient(app) as client:
        token = login(client, "customer1@example.com", "Customer1!")
        response = client.post(
            "/tickets",
            headers=auth_header(token),
            json={
                "message": "Missing subject",
                "channel": "Email",
            },
        )

    assert response.status_code == 422


def test_channel_filter_restricts_customer_tickets(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)
    monkeypatch.setattr(
        "customer_support_service.schedule_ticket_processing",
        lambda *args: True,
    )

    with TestClient(app) as client:
        token = login(client, "customer1@example.com", "Customer1!")
        client.post(
            "/tickets",
            headers=auth_header(token),
            json={"message": "Web request", "channel": "Web"},
        )
        client.post(
            "/tickets",
            headers=auth_header(token),
            json={"message": "Chat request", "channel": "Chat"},
        )
        response = client.get(
            "/tickets?channel=Chat",
            headers=auth_header(token),
        )

    assert response.status_code == 200
    assert response.json()["tickets"]
    assert all(
        ticket["channel"] == "Chat"
        for ticket in response.json()["tickets"]
    )


def test_chat_followup_stays_within_existing_ticket(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)
    scheduled = []
    monkeypatch.setattr(
        "customer_support_service.schedule_ticket_processing",
        lambda *args: scheduled.append(args) or True,
    )
    monkeypatch.setattr(
        "api.schedule_ticket_processing",
        lambda *args: scheduled.append(args) or True,
    )

    with TestClient(app) as client:
        token = login(client, "customer1@example.com", "Customer1!")
        created = client.post(
            "/tickets",
            headers=auth_header(token),
            json={"message": "Chat first message", "channel": "Chat"},
        )
        ticket_id = created.json()["ticket_id"]
        followed = client.post(
            f"/tickets/{ticket_id}/messages",
            headers=auth_header(token),
            json={"message": "Chat follow-up"},
        )

    assert created.status_code == 201
    assert followed.status_code == 201
    assert followed.json()["ticket_id"] == ticket_id
    assert len(scheduled) == 2
    assert scheduled[0][0] == ticket_id
    assert scheduled[1][0] == ticket_id
    with database.get_connection() as connection:
        messages = connection.execute(
            """
            SELECT message
            FROM ticket_messages
            WHERE ticket_id = ?
            ORDER BY message_id
            """,
            (ticket_id,),
        ).fetchall()
    assert [row["message"] for row in messages] == [
        "Chat first message",
        "Chat follow-up",
    ]


def test_customer_cannot_access_support_list(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)

    with TestClient(app) as client:
        token = login(client, "customer1@example.com", "Customer1!")
        with database.get_connection() as connection:
            connection.execute(
                """
                INSERT INTO tickets (
                    customer_id, message, department, status
                )
                VALUES (?, ?, ?, 'OPEN')
                """,
                ("CUST1001", "Customer ticket", "Order Management"),
            )

        response = client.get(
            "/tickets",
            headers=auth_header(token),
        )

    assert response.status_code == 200
    assert all(
        ticket["customer_id"] == "CUST1001"
        for ticket in response.json()["tickets"]
    )


def test_support_agent_department_filter(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)

    with TestClient(app) as client:
        token = login(client, "orders.agent@example.com", "Support1!")
        with database.get_connection() as connection:
            connection.execute(
                """
                INSERT INTO tickets (
                    customer_id, message, department, status
                )
                VALUES (?, ?, ?, 'OPEN')
                """,
                ("CUST1001", "Order ticket", "Order Management"),
            )
            connection.execute(
                """
                INSERT INTO tickets (
                    customer_id, message, department, status
                )
                VALUES (?, ?, ?, 'OPEN')
                """,
                ("CUST1001", "Finance ticket", "Finance and Billing"),
            )

        response = client.get(
            "/tickets",
            headers=auth_header(token),
        )

    assert response.status_code == 200
    tickets = response.json()["tickets"]
    assert tickets
    assert all(
        ticket["department"] == "Order Management"
        for ticket in tickets
    )


def test_support_agent_channel_filter_preserves_department(
    tmp_path,
    monkeypatch,
):
    isolated_database(tmp_path, monkeypatch)

    with TestClient(app) as client:
        token = login(client, "orders.agent@example.com", "Support1!")
        with database.get_connection() as connection:
            connection.execute(
                """
                INSERT INTO tickets (
                    customer_id, message, department, channel, status
                )
                VALUES (?, ?, ?, ?, 'OPEN')
                """,
                ("CUST1001", "Chat order", "Order Management", "Chat"),
            )
            connection.execute(
                """
                INSERT INTO tickets (
                    customer_id, message, department, channel, status
                )
                VALUES (?, ?, ?, ?, 'OPEN')
                """,
                ("CUST1001", "Email order", "Order Management", "Email"),
            )
            connection.execute(
                """
                INSERT INTO tickets (
                    customer_id, message, department, channel, status
                )
                VALUES (?, ?, ?, ?, 'OPEN')
                """,
                ("CUST1001", "Finance chat", "Finance and Billing", "Chat"),
            )

        response = client.get(
            "/tickets?channel=Chat",
            headers=auth_header(token),
        )

    assert response.status_code == 200
    assert response.json()["tickets"]
    assert all(
        ticket["channel"] == "Chat"
        and ticket["department"] == "Order Management"
        for ticket in response.json()["tickets"]
    )


def test_support_agent_cannot_access_other_department_ticket(
    tmp_path,
    monkeypatch,
):
    isolated_database(tmp_path, monkeypatch)

    with TestClient(app) as client:
        token = login(client, "orders.agent@example.com", "Support1!")
        with database.get_connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO tickets (
                    customer_id, message, department, status
                )
                VALUES (?, ?, ?, 'OPEN')
                """,
                ("CUST1001", "Finance ticket", "Finance and Billing"),
            )
            ticket_id = cursor.lastrowid

        response = client.get(
            f"/tickets/{ticket_id}",
            headers=auth_header(token),
        )

    assert response.status_code == 404


def test_approval_and_audit_require_manager(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)

    with TestClient(app) as client:
        support_token = login(
            client,
            "orders.agent@example.com",
            "Support1!",
        )
        approval_response = client.get(
            "/approvals",
            headers=auth_header(support_token),
        )
        audit_response = client.get(
            "/tickets/1/audit",
            headers=auth_header(support_token),
        )

    assert approval_response.status_code == 403
    assert audit_response.status_code == 403


def test_customer_cannot_call_approval_endpoint(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)

    with TestClient(app) as client:
        token = login(client, "customer1@example.com", "Customer1!")
        response = client.post(
            "/approvals/1/review",
            headers=auth_header(token),
            json={"decision": "APPROVED", "reason": "Test"},
        )

    assert response.status_code == 403


def test_repeatable_migration_preserves_business_records(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)
    seed_database()

    with database.get_connection() as connection:
        counts = {
            table: connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]
            for table in (
                "customers",
                "orders",
                "payments",
                "refunds",
                "tickets",
                "action_requests",
                "audit_logs",
            )
        }
        users = connection.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

    assert counts == {
        "customers": 5,
        "orders": 5,
        "payments": 5,
        "refunds": 1,
        "tickets": 0,
        "action_requests": 0,
        "audit_logs": 0,
    }
    assert users == 13


def test_remaining_department_accounts_are_idempotent(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)
    seed_database()

    with TestClient(app) as client:
        credentials = [
            ("customer.support@example.com", "Support4!", "Customer Support"),
            ("relations.agent@example.com", "Support5!", "Customer Relations"),
            ("logistics.agent@example.com", "Support6!", "Logistics"),
            ("subscription.agent@example.com", "Support7!", "Subscription Support"),
        ]
        for email, password, department in credentials:
            token = login(client, email, password)
            response = client.get(
                "/auth/me",
                headers=auth_header(token),
            )
            assert response.status_code == 200
            assert response.json()["user"]["role"] == "SUPPORT_AGENT"
            assert response.json()["user"]["department"] == department


def test_manager_can_access_approvals_and_dashboard(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)

    with TestClient(app) as client:
        token = login(client, "manager@example.com", "Manager1!")
        approvals = client.get(
            "/approvals",
            headers=auth_header(token),
        )
        dashboard = client.get(
            "/dashboard",
            headers=auth_header(token),
        )

    assert approvals.status_code == 200
    assert dashboard.status_code == 200


def test_manager_can_inspect_any_department_ticket(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)

    with TestClient(app) as client:
        token = login(client, "manager@example.com", "Manager1!")
        with database.get_connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO tickets (
                    customer_id, message, department, channel, status
                )
                VALUES (?, ?, ?, ?, 'RESOLVED')
                """,
                (
                    "CUST1001",
                    "Historical finance request",
                    "Finance and Billing",
                    "Email",
                ),
            )
            ticket_id = cursor.lastrowid

        response = client.get(
            f"/tickets/{ticket_id}",
            headers=auth_header(token),
        )

    assert response.status_code == 200
    assert response.json()["department"] == "Finance and Billing"
    assert response.json()["channel"] == "Email"
    assert response.json()["status"] == "RESOLVED"


def test_manager_dashboard_includes_channel_distribution(
    tmp_path,
    monkeypatch,
):
    isolated_database(tmp_path, monkeypatch)

    with TestClient(app) as client:
        token = login(client, "manager@example.com", "Manager1!")
        with database.get_connection() as connection:
            connection.execute(
                """
                INSERT INTO tickets (
                    customer_id, message, channel, status
                )
                VALUES (?, ?, ?, 'OPEN')
                """,
                ("CUST1001", "Web ticket", "Web"),
            )
            connection.execute(
                """
                INSERT INTO tickets (
                    customer_id, message, channel, status
                )
                VALUES (?, ?, ?, 'OPEN')
                """,
                ("CUST1001", "Chat ticket", "Chat"),
            )
            connection.execute(
                """
                INSERT INTO tickets (
                    customer_id, message, channel, status
                )
                VALUES (?, ?, ?, 'OPEN')
                """,
                ("CUST1001", "Email ticket", "Email"),
            )

        response = client.get(
            "/dashboard",
            headers=auth_header(token),
        )

    assert response.status_code == 200
    distribution = response.json()["channel_distribution"]
    assert distribution["Web"] >= 1
    assert distribution["Chat"] >= 1
    assert distribution["Email"] >= 1
    department_distribution = response.json()["department_distribution"]
    assert {
        "Account Support",
        "Order Management",
        "Finance and Billing",
        "Customer Support",
        "Customer Relations",
        "Logistics",
        "Subscription Support",
    }.issubset(department_distribution)


def test_manager_can_filter_historical_approvals(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)

    with TestClient(app) as client:
        token = login(client, "manager@example.com", "Manager1!")
        with database.get_connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO tickets (
                    customer_id, message, status
                )
                VALUES (?, ?, 'APPROVED_FOR_PROCESSING')
                """,
                ("CUST1001", "Historical approval"),
            )
            ticket_id = cursor.lastrowid
            cursor = connection.execute(
                """
                INSERT INTO action_requests (
                    ticket_id, action_type, details, status
                )
                VALUES (?, ?, ?, 'APPROVED')
                """,
                (
                    ticket_id,
                    "cancel_order",
                    '{"entities":{"order_id":"ORD1001"}}',
                ),
            )
            request_id = cursor.lastrowid
            connection.execute(
                """
                INSERT INTO audit_logs (
                    ticket_id, action, details
                )
                VALUES (?, 'APPROVAL_REVIEWED', ?)
                """,
                (
                    ticket_id,
                    '{"reviewer":"Demo Support Manager","reason":"Eligible"}',
                ),
            )

        response = client.get(
            "/approvals?status=APPROVED",
            headers=auth_header(token),
        )

    assert response.status_code == 200
    approval = next(
        item
        for item in response.json()["approvals"]
        if item["request_id"] == request_id
    )
    assert approval["status"] == "APPROVED"
    assert approval["reviewer"] == "Demo Support Manager"
    assert approval["review_reason"] == "Eligible"


def test_approval_notification_is_customer_visible_and_single(
    tmp_path,
    monkeypatch,
):
    isolated_database(tmp_path, monkeypatch)

    with TestClient(app) as client:
        token = login(client, "manager@example.com", "Manager1!")
        with database.get_connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO tickets (
                    customer_id, message, status
                )
                VALUES (?, ?, 'PENDING_APPROVAL')
                """,
                ("CUST1001", "Cancel my order"),
            )
            ticket_id = cursor.lastrowid
            cursor = connection.execute(
                """
                INSERT INTO action_requests (
                    ticket_id, action_type, details, status
                )
                VALUES (?, 'cancel_order', '{}', 'PENDING_APPROVAL')
                """,
                (ticket_id,),
            )
            request_id = cursor.lastrowid

        response = client.post(
            f"/approvals/{request_id}/review",
            headers=auth_header(token),
            json={
                "decision": "APPROVED",
                "reason": "Eligibility verified",
            },
        )
        duplicate = client.post(
            f"/approvals/{request_id}/review",
            headers=auth_header(token),
            json={
                "decision": "REJECTED",
                "reason": "Duplicate attempt",
            },
        )

    assert response.status_code == 200
    assert duplicate.status_code == 400
    with database.get_connection() as connection:
        messages = connection.execute(
            """
            SELECT sender_role, visibility, message
            FROM ticket_messages
            WHERE ticket_id = ?
            ORDER BY message_id
            """,
            (ticket_id,),
        ).fetchall()
    assert len(messages) == 1
    assert messages[-1]["sender_role"] == "SUPPORT_AGENT"
    assert messages[-1]["visibility"] == "CUSTOMER_VISIBLE"
    assert "not yet been executed" in messages[-1]["message"]


def test_rejection_notification_is_customer_visible(
    tmp_path,
    monkeypatch,
):
    isolated_database(tmp_path, monkeypatch)

    with TestClient(app) as client:
        token = login(client, "manager@example.com", "Manager1!")
        with database.get_connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO tickets (
                    customer_id, message, status
                )
                VALUES (?, ?, 'PENDING_APPROVAL')
                """,
                ("CUST1001", "Request a refund"),
            )
            ticket_id = cursor.lastrowid
            cursor = connection.execute(
                """
                INSERT INTO action_requests (
                    ticket_id, action_type, details, status
                )
                VALUES (?, 'get_refund', '{}', 'PENDING_APPROVAL')
                """,
                (ticket_id,),
            )
            request_id = cursor.lastrowid

        response = client.post(
            f"/approvals/{request_id}/review",
            headers=auth_header(token),
            json={
                "decision": "REJECTED",
                "reason": "Not eligible",
            },
        )

    assert response.status_code == 200
    with database.get_connection() as connection:
        ticket = connection.execute(
            "SELECT status FROM tickets WHERE ticket_id = ?",
            (ticket_id,),
        ).fetchone()
        message = connection.execute(
            """
            SELECT message
            FROM ticket_messages
            WHERE ticket_id = ?
            ORDER BY message_id DESC
            LIMIT 1
            """,
            (ticket_id,),
        ).fetchone()
    assert ticket["status"] == "REJECTED"
    assert "No action has been performed" in message["message"]

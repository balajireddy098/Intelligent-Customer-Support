from fastapi.testclient import TestClient

import database
from api import app
from customer_support_service import (
    process_ticket_background,
    recover_interrupted_processing,
)
from seed_database import seed_database
from support_tools import get_customer_orders
from ticket_service import (
    add_ticket_message,
    apply_ai_result,
    create_ticket_immediately,
    get_ticket,
    get_ticket_messages,
    mark_ticket_processing,
    transition_ticket,
)


def isolated_database(tmp_path, monkeypatch):
    db_path = tmp_path / "phase-c.db"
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


def headers(token):
    return {"Authorization": f"Bearer {token}"}


def test_immediate_ticket_persistence(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)
    ticket = create_ticket_immediately(
        "CUST1001",
        "Where is my laptop?",
        "Web",
    )

    assert ticket["ticket_id"] > 0
    assert ticket["status"] == "OPEN"
    assert get_ticket(ticket["ticket_id"], "CUST1001") is not None
    messages = get_ticket_messages(ticket["ticket_id"])
    assert messages[0]["sender_role"] == "CUSTOMER"


def test_background_processing_success(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)
    monkeypatch.setattr(
        "customer_support_service.run_support_agent",
        lambda customer_id, message, max_steps=3, conversation=None: {
            "classification": {
                "category": "ORDER",
                "intent": "track_order",
                "priority": "MEDIUM",
                "department": "Order Management",
                "sentiment": "NEUTRAL",
                "entities": {},
            },
            "status": "ANSWERED",
            "response": "Your order information was retrieved.",
            "tool_results": [],
        },
    )
    ticket = create_ticket_immediately(
        "CUST1001",
        "Where is my laptop?",
    )
    process_ticket_background(
        ticket["ticket_id"],
        "CUST1001",
        "Where is my laptop?",
        [{"role": "user", "content": "Where is my laptop?"}],
    )

    row = get_ticket(ticket["ticket_id"], "CUST1001")
    assert row["status"] == "ANSWERED"
    assert row["response"] == "Your order information was retrieved."


def test_background_processing_failure_is_escalated(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)
    monkeypatch.setattr(
        "customer_support_service.run_support_agent",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            RuntimeError("mocked processing failure")
        ),
    )
    ticket = create_ticket_immediately(
        "CUST1001",
        "Please help",
    )
    process_ticket_background(
        ticket["ticket_id"],
        "CUST1001",
        "Please help",
        [],
    )

    row = get_ticket(ticket["ticket_id"], "CUST1001")
    assert row["status"] == "ESCALATED"
    assert "mocked processing failure" in row["processing_error"]


def test_interrupted_processing_recovery(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)
    ticket = create_ticket_immediately(
        "CUST1001",
        "Interrupted request",
    )
    with database.get_connection() as connection:
        connection.execute(
            """
            UPDATE tickets
            SET status = 'PROCESSING',
                processing_owner = 'dead-worker'
            WHERE ticket_id = ?
            """,
            (ticket["ticket_id"],),
        )

    scheduled = []
    monkeypatch.setattr(
        "customer_support_service.schedule_ticket_processing",
        lambda *args: scheduled.append(args) or True,
    )
    recover_interrupted_processing()
    row = get_ticket(ticket["ticket_id"], "CUST1001")
    assert row["status"] == "OPEN"
    assert "interrupted" in row["processing_error"]
    assert len(scheduled) == 1
    assert scheduled[0][0] == ticket["ticket_id"]


def test_recovered_open_ticket_schedules_latest_conversation(
    tmp_path,
    monkeypatch,
):
    isolated_database(tmp_path, monkeypatch)
    ticket = create_ticket_immediately(
        "CUST1001",
        "Initial request",
    )
    add_ticket_message(
        ticket["ticket_id"],
        "CUSTOMER",
        "My order is ORD1001.",
        "CUSTOMER_VISIBLE",
    )
    with database.get_connection() as connection:
        connection.execute(
            """
            UPDATE tickets
            SET status = 'OPEN',
                processing_error =
                    'Processing interrupted; queued for retry'
            WHERE ticket_id = ?
            """,
            (ticket["ticket_id"],),
        )

    scheduled = []
    monkeypatch.setattr(
        "customer_support_service.schedule_ticket_processing",
        lambda *args: scheduled.append(args) or True,
    )
    recover_interrupted_processing()

    assert len(scheduled) == 1
    ticket_id, customer_id, latest_message, conversation = scheduled[0]
    assert ticket_id == ticket["ticket_id"]
    assert customer_id == "CUST1001"
    assert latest_message == "My order is ORD1001."
    assert [item["content"] for item in conversation] == [
        "Initial request",
        "My order is ORD1001.",
    ]


def test_schedule_ticket_processing_prevents_duplicate_worker(
    tmp_path,
    monkeypatch,
):
    isolated_database(tmp_path, monkeypatch)
    from customer_support_service import (
        _processing_locks,
        schedule_ticket_processing,
    )

    _processing_locks.clear()
    started = []

    class FakeThread:
        def __init__(self, *args, **kwargs):
            started.append((args, kwargs))

        def start(self):
            return None

    monkeypatch.setattr(
        "customer_support_service.threading.Thread",
        FakeThread,
    )

    assert schedule_ticket_processing(
        777,
        "CUST1001",
        "test",
        [],
    )
    assert not schedule_ticket_processing(
        777,
        "CUST1001",
        "test",
        [],
    )
    assert len(started) == 1
    _processing_locks.clear()


def test_followup_processing_status_can_be_claimed(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)
    ticket = create_ticket_immediately(
        "CUST1001",
        "Follow-up request",
    )
    with database.get_connection() as connection:
        connection.execute(
            """
            UPDATE tickets
            SET status = 'PROCESSING',
                processing_owner = NULL
            WHERE ticket_id = ?
            """,
            (ticket["ticket_id"],),
        )

    assert mark_ticket_processing(
        ticket["ticket_id"],
        "thread-followup",
    )
    row = get_ticket(ticket["ticket_id"], "CUST1001")
    assert row["processing_owner"] == "thread-followup"


def test_superseded_processing_attempt_records_audit(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)
    ticket = create_ticket_immediately(
        "CUST1001",
        "Superseded request",
    )
    with database.get_connection() as connection:
        connection.execute(
            """
            UPDATE tickets
            SET status = 'RESOLVED',
                manual_decision = 1
            WHERE ticket_id = ?
            """,
            (ticket["ticket_id"],),
        )

    process_ticket_background(
        ticket["ticket_id"],
        "CUST1001",
        "Superseded request",
        [],
    )

    with database.get_connection() as connection:
        action = connection.execute(
            """
            SELECT action
            FROM audit_logs
            WHERE ticket_id = ?
            ORDER BY log_id DESC
            LIMIT 1
            """,
            (ticket["ticket_id"],),
        ).fetchone()
    assert action["action"] == "AI_PROCESSING_SUPERSEDED"


def test_conversation_context_is_persisted(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)
    ticket = create_ticket_immediately(
        "CUST1001",
        "I need help",
    )
    add_ticket_message(
        ticket["ticket_id"],
        "SUPPORT_AGENT",
        "Please provide the order reference.",
    )
    add_ticket_message(
        ticket["ticket_id"],
        "CUSTOMER",
        "It is the laptop.",
    )

    messages = get_ticket_messages(ticket["ticket_id"])
    assert [message["sender_role"] for message in messages][-2:] == [
        "SUPPORT_AGENT",
        "CUSTOMER",
    ]


def test_authorized_customer_orders(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)
    result = get_customer_orders("CUST1001")
    assert result["success"] is True
    assert {row["order_id"] for row in result["data"]["orders"]} == {
        "ORD1001",
        "ORD1005",
    }


def test_ambiguous_customer_orders_are_not_resolved(
    tmp_path,
    monkeypatch,
):
    isolated_database(tmp_path, monkeypatch)
    result = get_customer_orders("CUST1001")
    assert len(result["data"]["orders"]) == 2


def test_customer_cannot_view_other_ticket(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)
    ticket = create_ticket_immediately(
        "CUST1002",
        "Private request",
    )

    with TestClient(app) as client:
        token = login(client, "customer1@example.com", "Customer1!")
        response = client.get(
            f"/tickets/{ticket['ticket_id']}",
            headers=headers(token),
        )

    assert response.status_code == 404


def test_department_support_and_manual_resolution(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)
    ticket = create_ticket_immediately(
        "CUST1001",
        "Need order help",
    )
    with database.get_connection() as connection:
        connection.execute(
            """
            UPDATE tickets
            SET department = 'Order Management',
                status = 'ESCALATED'
            WHERE ticket_id = ?
            """,
            (ticket["ticket_id"],),
        )

    with TestClient(app) as client:
        token = login(client, "orders.agent@example.com", "Support1!")
        response = client.post(
            f"/tickets/{ticket['ticket_id']}/support-response",
            headers=headers(token),
            json={
                "message": "Our support team has updated the order.",
                "status": "RESOLVED",
            },
        )

    assert response.status_code == 201
    row = get_ticket(ticket["ticket_id"], "CUST1001")
    assert row["status"] == "RESOLVED"
    assert row["manual_decision"] == 1


def test_response_then_resolution_does_not_duplicate_message(
    tmp_path,
    monkeypatch,
):
    isolated_database(tmp_path, monkeypatch)
    ticket = create_ticket_immediately(
        "CUST1001",
        "Need order help",
    )
    with database.get_connection() as connection:
        connection.execute(
            """
            UPDATE tickets
            SET department = 'Order Management',
                status = 'ESCALATED'
            WHERE ticket_id = ?
            """,
            (ticket["ticket_id"],),
        )

    with TestClient(app) as client:
        token = login(client, "orders.agent@example.com", "Support1!")
        response = client.post(
            f"/tickets/{ticket['ticket_id']}/support-response",
            headers=headers(token),
            json={
                "message": "We have updated the order.",
                "status": "ANSWERED",
            },
        )
        resolution = client.post(
            f"/tickets/{ticket['ticket_id']}/support-response",
            headers=headers(token),
            json={"status": "RESOLVED"},
        )

    assert response.status_code == 201
    assert resolution.status_code == 201
    messages = get_ticket_messages(ticket["ticket_id"])
    assert [item["message"] for item in messages].count(
        "We have updated the order."
    ) == 1
    with database.get_connection() as connection:
        actions = [
            row["action"]
            for row in connection.execute(
                """
                SELECT action
                FROM audit_logs
                WHERE ticket_id = ?
                ORDER BY log_id
                """,
                (ticket["ticket_id"],),
            ).fetchall()
        ]
    assert "MANUAL_SUPPORT_RESPONSE" in actions
    assert "TICKET_RESOLVED" in actions


def test_invalid_status_transition(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)
    ticket = create_ticket_immediately(
        "CUST1001",
        "Invalid transition",
    )
    with database.get_connection() as connection:
        connection.execute(
            "UPDATE tickets SET status = 'RESOLVED' WHERE ticket_id = ?",
            (ticket["ticket_id"],),
        )
        try:
            transition_ticket(connection, ticket["ticket_id"], "PROCESSING")
        except ValueError as error:
            assert "Invalid status transition" in str(error)
        else:
            raise AssertionError("Resolved ticket should not reopen")


def test_duplicate_sensitive_action_requests(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)
    ticket = create_ticket_immediately(
        "CUST1001",
        "Cancel laptop order ORD1001",
    )
    result = {
        "classification": {
            "category": "ORDER",
            "intent": "cancel_order",
            "priority": "HIGH",
            "department": "Order Management",
            "sentiment": "NEGATIVE",
            "entities": {"order_id": "ORD1001"},
        },
        "status": "PENDING_APPROVAL",
        "response": "Approval is required.",
        "tool_results": [],
    }
    apply_ai_result(ticket["ticket_id"], result)
    apply_ai_result(ticket["ticket_id"], result)

    with database.get_connection() as connection:
        count = connection.execute(
            """
            SELECT COUNT(*)
            FROM action_requests
            WHERE operation_key = 'cancel_order:ORD1001'
              AND status = 'PENDING_APPROVAL'
            """
        ).fetchone()[0]
    assert count == 1


def test_internal_recommendation_is_hidden_from_customer(tmp_path, monkeypatch):
    isolated_database(tmp_path, monkeypatch)
    ticket = create_ticket_immediately(
        "CUST1001",
        "Escalate this",
    )
    apply_ai_result(
        ticket["ticket_id"],
        {
            "classification": {
                "category": "CONTACT",
                "intent": "contact_human_agent",
                "priority": "HIGH",
                "department": "Customer Support",
                "sentiment": "NEGATIVE",
                "entities": {},
            },
            "status": "ESCALATED",
            "response": "A specialist will review this.",
            "tool_results": [{"tool": "get_customer_details", "result": {"secret": "internal"}}],
        },
    )

    with TestClient(app) as client:
        token = login(client, "customer1@example.com", "Customer1!")
        response = client.get(
            f"/tickets/{ticket['ticket_id']}",
            headers=headers(token),
        )

    body = response.json()
    assert "ai_recommendation" not in body
    assert "internal_tool_results" not in body


def test_ai_result_cannot_overwrite_manual_support_decision(
    tmp_path,
    monkeypatch,
):
    isolated_database(tmp_path, monkeypatch)
    ticket = create_ticket_immediately(
        "CUST1001",
        "Need order help",
    )
    with database.get_connection() as connection:
        connection.execute(
            """
            UPDATE tickets
            SET status = 'ANSWERED',
                response = 'Employee response',
                manual_decision = 1
            WHERE ticket_id = ?
            """,
            (ticket["ticket_id"],),
        )

    apply_ai_result(
        ticket["ticket_id"],
        {
            "classification": {
                "category": "ORDER",
                "intent": "track_order",
                "priority": "MEDIUM",
                "department": "Order Management",
                "sentiment": "NEUTRAL",
                "entities": {},
            },
            "status": "ANSWERED",
            "response": "Late AI response",
            "tool_results": [],
        },
    )

    row = get_ticket(ticket["ticket_id"], "CUST1001")
    assert row["status"] == "ANSWERED"
    assert row["response"] == "Employee response"

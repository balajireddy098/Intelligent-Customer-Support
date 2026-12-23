import json
from contextlib import closing

from database import get_connection


def write_audit(connection, ticket_id, action, details):

    connection.execute(
        """
        INSERT INTO audit_logs (
            ticket_id, action, details
        )
        VALUES (?, ?, ?)
        """,
        (
            ticket_id,
            action,
            json.dumps(details)
        )
    )


def save_ticket(customer_id, message, channel, result):

    classification = result["classification"]

    with closing(get_connection()) as connection:

        with connection:

            cursor = connection.execute(
                """
                INSERT INTO tickets (
                    customer_id,
                    message,
                    channel,
                    category,
                    intent,
                    priority,
                    department,
                    sentiment,
                    response,
                    status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    customer_id,
                    message,
                    channel,
                    classification["category"],
                    classification["intent"],
                    classification["priority"],
                    classification["department"],
                    classification["sentiment"],
                    result["response"],
                    result["status"]
                )
            )

            ticket_id = cursor.lastrowid

            write_audit(
                connection,
                ticket_id,
                "TICKET_CREATED",
                {"channel": channel}
            )

            write_audit(
                connection,
                ticket_id,
                "TICKET_CLASSIFIED",
                classification
            )

            for item in result.get("tool_results", []):

                write_audit(
                    connection,
                    ticket_id,
                    "TOOL_EXECUTED",
                    item
                )

            request_id = None

            if result["status"] == "PENDING_APPROVAL":

                cursor = connection.execute(
                    """
                    INSERT INTO action_requests (
                        ticket_id,
                        action_type,
                        details,
                        status
                    )
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        ticket_id,
                        classification["intent"],
                        json.dumps({
                            "customer_id": customer_id,
                            "message": message,
                            "entities": classification["entities"],
                            "tool_results": result.get(
                                "tool_results", []
                            )
                        }),
                        "PENDING_APPROVAL"
                    )
                )

                request_id = cursor.lastrowid

                write_audit(
                    connection,
                    ticket_id,
                    "APPROVAL_REQUEST_CREATED",
                    {"request_id": request_id}
                )

            elif result["status"] == "ESCALATED":

                write_audit(
                    connection,
                    ticket_id,
                    "TICKET_ESCALATED",
                    {
                        "department":
                            classification["department"],
                        "priority":
                            classification["priority"]
                    }
                )

            write_audit(
                connection,
                ticket_id,
                "TICKET_STATUS_UPDATED",
                {"status": result["status"]}
            )

    return {
        "ticket_id": ticket_id,
        "request_id": request_id,
        "status": result["status"],
        "classification": classification,
        "response": result["response"],
        "tool_results": result.get("tool_results", [])
    }


def get_ticket(ticket_id, customer_id=None, department=None):

    with closing(get_connection()) as connection:
        if customer_id:
            row = connection.execute(
                """
                SELECT *
                FROM tickets
                WHERE ticket_id = ?
                AND customer_id = ?
                """,
                (ticket_id, customer_id)
            ).fetchone()
        elif department:
            row = connection.execute(
                """
                SELECT *
                FROM tickets
                WHERE ticket_id = ?
                AND department = ?
                """,
                (ticket_id, department)
            ).fetchone()
        else:
            row = connection.execute(
                """
                SELECT *
                FROM tickets
                WHERE ticket_id = ?
                """,
                (ticket_id,)
            ).fetchone()

        return dict(row) if row else None


def list_tickets(customer_id=None, department=None):

    with closing(get_connection()) as connection:
        if customer_id:
            rows = connection.execute(
                """
                SELECT *
                FROM tickets
                WHERE customer_id = ?
                ORDER BY ticket_id DESC
                """,
                (customer_id,)
            ).fetchall()
        elif department:
            rows = connection.execute(
                """
                SELECT *
                FROM tickets
                WHERE department = ?
                ORDER BY ticket_id DESC
                """,
                (department,)
            ).fetchall()
        else:
            rows = connection.execute(
                """
                SELECT *
                FROM tickets
                ORDER BY ticket_id DESC
                """
            ).fetchall()

        return [dict(row) for row in rows]


def get_audit_logs(ticket_id):

    with closing(get_connection()) as connection:

        rows = connection.execute(
            """
            SELECT *
            FROM audit_logs
            WHERE ticket_id = ?
            ORDER BY log_id
            """,
            (ticket_id,)
        ).fetchall()

        return [dict(row) for row in rows]


VALID_STATUS_TRANSITIONS = {
    "OPEN": {
        "PROCESSING",
        "AWAITING_INFORMATION",
        "ANSWERED",
        "ESCALATED",
        "RESOLVED",
    },
    "PROCESSING": {
        "OPEN",
        "AWAITING_INFORMATION",
        "ANSWERED",
        "ESCALATED",
        "PENDING_APPROVAL",
        "RESOLVED",
    },
    "AWAITING_INFORMATION": {
        "PROCESSING",
        "ANSWERED",
        "ESCALATED",
        "PENDING_APPROVAL",
        "RESOLVED",
    },
    "ANSWERED": {"PROCESSING", "AWAITING_INFORMATION", "ESCALATED", "RESOLVED"},
    "ESCALATED": {
        "PROCESSING",
        "AWAITING_INFORMATION",
        "PENDING_APPROVAL",
        "ANSWERED",
        "RESOLVED",
    },
    "PENDING_APPROVAL": {
        "APPROVED_FOR_PROCESSING",
        "REJECTED",
        "ESCALATED",
        "RESOLVED",
    },
    "APPROVED_FOR_PROCESSING": {"RESOLVED", "REJECTED"},
    "REJECTED": {"RESOLVED", "ESCALATED"},
    "RESOLVED": set(),
}


def transition_ticket(connection, ticket_id, new_status):
    row = connection.execute(
        "SELECT status FROM tickets WHERE ticket_id = ?",
        (ticket_id,),
    ).fetchone()
    if not row:
        raise ValueError("Ticket not found")

    current = row["status"]
    if current == new_status:
        return

    allowed = VALID_STATUS_TRANSITIONS.get(current, set())
    if new_status not in allowed:
        raise ValueError(
            f"Invalid status transition: {current} -> {new_status}"
        )

    connection.execute(
        """
        UPDATE tickets
        SET status = ?, updated_at = CURRENT_TIMESTAMP
        WHERE ticket_id = ?
        """,
        (new_status, ticket_id),
    )


def create_ticket_immediately(
    customer_id,
    message,
    channel="Web",
    subject=None,
):
    with closing(get_connection()) as connection:
        with connection:
            cursor = connection.execute(
                """
                INSERT INTO tickets (
                    customer_id, message, channel, email_subject, status
                )
                VALUES (?, ?, ?, ?, 'OPEN')
                """,
                (customer_id, message, channel, subject),
            )
            ticket_id = cursor.lastrowid
            connection.execute(
                """
                INSERT INTO ticket_messages (
                    ticket_id, sender_role, visibility, message
                )
                VALUES (?, 'CUSTOMER', 'CUSTOMER_VISIBLE', ?)
                """,
                (ticket_id, message),
            )
            write_audit(
                connection,
                ticket_id,
                "TICKET_CREATED",
                {"channel": channel},
            )

    return {
        "ticket_id": ticket_id,
        "status": "OPEN",
    }


def mark_ticket_processing(ticket_id, owner):
    with closing(get_connection()) as connection:
        with connection:
            cursor = connection.execute(
                """
                UPDATE tickets
                SET status = 'PROCESSING',
                    processing_owner = ?,
                    processing_started_at = CURRENT_TIMESTAMP,
                    processing_error = NULL,
                    updated_at = CURRENT_TIMESTAMP
                WHERE ticket_id = ?
                  AND status IN (
                      'OPEN',
                      'PROCESSING',
                      'AWAITING_INFORMATION',
                      'ANSWERED',
                      'ESCALATED',
                      'REJECTED'
                  )
                  AND (
                      processing_owner IS NULL
                      OR processing_owner = ?
                  )
                """,
                (owner, ticket_id, owner),
            )
            if cursor.rowcount != 1:
                return False
            write_audit(
                connection,
                ticket_id,
                "AI_PROCESSING_STARTED",
                {"owner": owner},
            )
    return True


def get_ticket_messages(ticket_id, include_internal=False):
    with closing(get_connection()) as connection:
        if include_internal:
            rows = connection.execute(
                """
                SELECT message_id, sender_role, visibility,
                       message, created_at
                FROM ticket_messages
                WHERE ticket_id = ?
                ORDER BY message_id
                """,
                (ticket_id,),
            ).fetchall()
        else:
            rows = connection.execute(
                """
                SELECT message_id, sender_role, visibility,
                       message, created_at
                FROM ticket_messages
                WHERE ticket_id = ?
                  AND visibility = 'CUSTOMER_VISIBLE'
                  AND sender_role != 'INTERNAL'
                ORDER BY message_id
                """,
                (ticket_id,),
            ).fetchall()
        return [dict(row) for row in rows]


def add_ticket_message(
    ticket_id,
    sender_role,
    message,
    visibility="CUSTOMER_VISIBLE",
):
    with closing(get_connection()) as connection:
        with connection:
            cursor = connection.execute(
                """
                INSERT INTO ticket_messages (
                    ticket_id, sender_role, visibility, message
                )
                VALUES (?, ?, ?, ?)
                """,
                (ticket_id, sender_role, visibility, message),
            )
            write_audit(
                connection,
                ticket_id,
                "CONVERSATION_MESSAGE_ADDED",
                {
                    "sender_role": sender_role,
                    "visibility": visibility,
                },
            )
    return cursor.lastrowid


def add_internal_recommendation(ticket_id, recommendation, tool_results=None):
    with closing(get_connection()) as connection:
        with connection:
            connection.execute(
                """
                UPDATE tickets
                SET ai_recommendation = ?,
                    internal_tool_results = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE ticket_id = ?
                """,
                (
                    recommendation,
                    json.dumps(tool_results or []),
                    ticket_id,
                ),
            )
            write_audit(
                connection,
                ticket_id,
                "AI_RECOMMENDATION_CREATED",
                {"recommendation": bool(recommendation)},
            )


def apply_ai_result(ticket_id, result):
    classification = result.get("classification") or {}
    status = result.get("status") or "ESCALATED"

    with closing(get_connection()) as connection:
        with connection:
            ticket = connection.execute(
                "SELECT status, manual_decision FROM tickets WHERE ticket_id = ?",
                (ticket_id,),
            ).fetchone()
            if not ticket:
                return
            if ticket["manual_decision"] == 1:
                return

            current = ticket["status"]
            if current == "RESOLVED":
                return

            if status not in VALID_STATUS_TRANSITIONS.get(current, set()):
                if current != "PROCESSING" or status not in {
                    "PROCESSING",
                    "AWAITING_INFORMATION",
                    "ANSWERED",
                    "ESCALATED",
                    "PENDING_APPROVAL",
                    "RESOLVED",
                }:
                    status = "ESCALATED"

            response = result.get("response") or ""

            connection.execute(
                """
                UPDATE tickets
                SET category = ?,
                    intent = ?,
                    priority = ?,
                    department = ?,
                    sentiment = ?,
                    response = ?,
                    status = ?,
                    processing_owner = NULL,
                    processing_error = NULL,
                    ai_recommendation = ?,
                    internal_tool_results = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE ticket_id = ?
                """,
                (
                    classification.get("category"),
                    classification.get("intent"),
                    classification.get("priority"),
                    classification.get("department"),
                    classification.get("sentiment"),
                    response,
                    status,
                    result.get("internal_recommendation")
                    or (response if status == "ESCALATED" else ""),
                    json.dumps(result.get("tool_results") or []),
                    ticket_id,
                ),
            )

            if response:
                connection.execute(
                    """
                    INSERT INTO ticket_messages (
                        ticket_id, sender_role, visibility, message
                    )
                    VALUES (?, 'AI', 'CUSTOMER_VISIBLE', ?)
                    """,
                    (ticket_id, response),
                )

            write_audit(
                connection,
                ticket_id,
                "AI_PROCESSING_COMPLETED",
                {"status": status, "classification": classification},
            )

            for item in result.get("tool_results") or []:
                write_audit(
                    connection,
                    ticket_id,
                    "TOOL_EXECUTED",
                    item,
                )

            if status == "PENDING_APPROVAL":
                classification_entities = classification.get("entities") or {}
                order_id = (
                    classification_entities.get("order_id")
                    or classification_entities.get("order")
                )
                action_type = classification.get("intent") or "UNKNOWN_ACTION"
                if action_type in {
                    "cancel_order",
                    "change_order",
                    "get_refund",
                } and not order_id:
                    status = "ESCALATED"
                    connection.execute(
                        """
                        UPDATE tickets
                        SET status = 'ESCALATED',
                            response =
                                'Please confirm the specific order before '
                                'this sensitive action is reviewed.',
                            updated_at = CURRENT_TIMESTAMP
                        WHERE ticket_id = ?
                        """,
                        (ticket_id,),
                    )
                    write_audit(
                        connection,
                        ticket_id,
                        "SENSITIVE_ACTION_REQUIRES_ORDER_CONFIRMATION",
                        {"action_type": action_type},
                    )
                if status != "PENDING_APPROVAL":
                    return
                operation_key = (
                    f"{action_type}:{order_id}"
                    if order_id
                    else f"{ticket_id}:{action_type}"
                )
                existing = connection.execute(
                    """
                    SELECT request_id
                    FROM action_requests
                    WHERE operation_key = ?
                      AND status = 'PENDING_APPROVAL'
                    """,
                    (operation_key,),
                ).fetchone()
                if not existing:
                    cursor = connection.execute(
                        """
                        INSERT INTO action_requests (
                            ticket_id, action_type, details, status,
                            operation_key
                        )
                        VALUES (?, ?, ?, 'PENDING_APPROVAL', ?)
                        """,
                        (
                            ticket_id,
                            action_type,
                            json.dumps({
                                "entities": classification_entities,
                                "tool_results": result.get("tool_results") or [],
                            }),
                            operation_key,
                        ),
                    )
                    write_audit(
                        connection,
                        ticket_id,
                        "APPROVAL_REQUEST_CREATED",
                        {"request_id": cursor.lastrowid},
                    )
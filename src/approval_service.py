from contextlib import closing
import json

from database import get_connection
from ticket_service import write_audit


def list_approvals(status=None):

    with closing(get_connection()) as connection:

        rows = connection.execute(
            """
            SELECT *
            FROM action_requests
            WHERE (? IS NULL OR status = ?)
            ORDER BY request_id DESC
            """
            ,
            (status, status),
        ).fetchall()

        approvals = []
        for row in rows:
            approval = dict(row)
            if approval["status"] != "PENDING_APPROVAL":
                audit = connection.execute(
                    """
                    SELECT details, created_at
                    FROM audit_logs
                    WHERE ticket_id = ?
                      AND action = 'APPROVAL_REVIEWED'
                    ORDER BY log_id DESC
                    LIMIT 1
                    """,
                    (approval["ticket_id"],),
                ).fetchone()
                if audit:
                    try:
                        details = json.loads(audit["details"] or "{}")
                    except (json.JSONDecodeError, TypeError):
                        details = {}
                    approval["reviewer"] = details.get("reviewer")
                    approval["review_reason"] = details.get("reason")
                    approval["reviewed_at"] = audit["created_at"]
            approvals.append(approval)

        return approvals


def list_pending_approvals():
    return list_approvals("PENDING_APPROVAL")


def review_request(request_id, decision, reviewer, reason):

    decision = decision.strip().upper()

    if decision not in {"APPROVED", "REJECTED"}:
        raise ValueError("Invalid approval decision")

    if not reviewer.strip() or not reason.strip():
        raise ValueError("Reviewer and reason are required")

    with closing(get_connection()) as connection:

        with connection:

            request = connection.execute(
                """
                SELECT *
                FROM action_requests
                WHERE request_id = ?
                """,
                (request_id,)
            ).fetchone()

            if not request:
                raise ValueError("Approval request not found")

            cursor = connection.execute(
                """
                UPDATE action_requests
                SET status = ?
                WHERE request_id = ?
                AND status = 'PENDING_APPROVAL'
                """,
                (decision, request_id)
            )

            if cursor.rowcount != 1:
                raise ValueError(
                    "Request has already been reviewed"
                )

            ticket_id = request["ticket_id"]

            ticket_status = (
                "APPROVED_FOR_PROCESSING"
                if decision == "APPROVED"
                else "REJECTED"
            )

            response = (
                "Your request has been approved for processing. "
                "The requested action has not yet been executed."
                if decision == "APPROVED"
                else "Your request was not approved. "
                     "No action has been performed."
            )

            connection.execute(
                """
                UPDATE tickets
                SET status = ?,
                    response = ?,
                    manual_decision = 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE ticket_id = ?
                """,
                (ticket_status, response, ticket_id)
            )

            connection.execute(
                """
                INSERT INTO ticket_messages (
                    ticket_id, sender_role, visibility, message
                )
                VALUES (?, 'SUPPORT_AGENT', 'CUSTOMER_VISIBLE', ?)
                """,
                (ticket_id, response),
            )

            write_audit(
                connection,
                ticket_id,
                "APPROVAL_REVIEWED",
                {
                    "request_id": request_id,
                    "decision": decision,
                    "reviewer": reviewer,
                    "reason": reason
                }
            )

    return {
        "request_id": request_id,
        "ticket_id": ticket_id,
        "decision": decision,
        "ticket_status": ticket_status
    }
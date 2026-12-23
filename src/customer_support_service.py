import threading
import logging
import time

from database import get_connection
from support_agent import run_support_agent
from support_tools import get_customer_details
from ticket_service import (
    add_ticket_message,
    apply_ai_result,
    create_ticket_immediately,
    mark_ticket_processing,
    write_audit,
)


_processing_locks = set()
_processing_locks_guard = threading.Lock()
logger = logging.getLogger(__name__)


def _conversation_for_ticket(ticket_id):
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT sender_role, message
            FROM ticket_messages
            WHERE ticket_id = ?
              AND visibility = 'CUSTOMER_VISIBLE'
              AND sender_role != 'INTERNAL'
            ORDER BY message_id
            """,
            (ticket_id,),
        ).fetchall()

    return [
        {
            "role": (
                "user"
                if row["sender_role"] == "CUSTOMER"
                else "assistant"
            ),
            "content": row["message"],
        }
        for row in rows[-20:]
    ]


def schedule_ticket_processing(ticket_id, customer_id, message, conversation):
    with _processing_locks_guard:
        if ticket_id in _processing_locks:
            return False
        _processing_locks.add(ticket_id)

    worker = threading.Thread(
        target=process_ticket_background,
        args=(ticket_id, customer_id, message, conversation, True),
        daemon=True,
        name=f"ticket-processing-{ticket_id}",
    )
    try:
        worker.start()
    except Exception:
        with _processing_locks_guard:
            _processing_locks.discard(ticket_id)
        raise
    return True


def recover_interrupted_processing():
    recovered = []
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT ticket_id, customer_id, message, status
            FROM tickets
            WHERE status = 'PROCESSING'
               OR (
                   status = 'OPEN'
                   AND processing_error =
                       'Processing interrupted; queued for retry'
               )
            """
        ).fetchall()
        for row in rows:
            if row["status"] == "PROCESSING":
                connection.execute(
                    """
                    UPDATE tickets
                    SET status = 'OPEN',
                        processing_owner = NULL,
                        processing_error =
                            'Processing interrupted; queued for retry',
                        updated_at = CURRENT_TIMESTAMP
                    WHERE ticket_id = ?
                    """,
                    (row["ticket_id"],),
                )
                write_audit(
                    connection,
                    row["ticket_id"],
                    "PROCESSING_RECOVERED",
                    {"reason": "interrupted processing"},
                )
            recovered.append(dict(row))

    for ticket in recovered:
        conversation = _conversation_for_ticket(ticket["ticket_id"])
        latest_message = (
            conversation[-1]["content"]
            if conversation
            else ticket["message"]
        )
        schedule_ticket_processing(
            ticket["ticket_id"],
            ticket["customer_id"],
            latest_message,
            conversation,
        )


def process_ticket_background(
    ticket_id,
    customer_id,
    message,
    conversation,
    lock_claimed=False,
):
    started_at = time.monotonic()
    owner = f"thread-{threading.get_ident()}"
    if not lock_claimed:
        with _processing_locks_guard:
            if ticket_id in _processing_locks:
                return
            _processing_locks.add(ticket_id)

    try:
        if not mark_ticket_processing(ticket_id, owner):
            with get_connection() as connection:
                with connection:
                    write_audit(
                        connection,
                        ticket_id,
                        "AI_PROCESSING_SUPERSEDED",
                        {"reason": "ticket state or owner changed"},
                    )
            return

        result = run_support_agent(
            customer_id,
            message,
            conversation=conversation,
        )
        apply_ai_result(ticket_id, result)
        logger.info(
            "Ticket processing completed",
            extra={
                "ticket_id": ticket_id,
                "duration_ms": round(
                    (time.monotonic() - started_at) * 1000,
                    2,
                ),
                "status": result.get("status"),
            },
        )
    except Exception as error:
        with get_connection() as connection:
            with connection:
                connection.execute(
                    """
                    UPDATE tickets
                    SET status = 'ESCALATED',
                        processing_owner = NULL,
                        processing_error = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE ticket_id = ?
                    """,
                    (str(error)[:500], ticket_id),
                )
                write_audit(
                    connection,
                    ticket_id,
                    "AI_PROCESSING_FAILED",
                    {"error": str(error)[:500]},
                )
        logger.exception(
            "Ticket processing failed",
            extra={
                "ticket_id": ticket_id,
                "duration_ms": round(
                    (time.monotonic() - started_at) * 1000,
                    2,
                ),
                "error_type": type(error).__name__,
            },
        )
    finally:
        with _processing_locks_guard:
            _processing_locks.discard(ticket_id)


def submit_ticket(customer_id, message, channel="Web", subject=None):

    customer_id = customer_id.strip().upper()
    message = message.strip()

    if not message:
        raise ValueError("Customer message is required")

    if len(message) > 4000:
        raise ValueError("Customer message is too long")

    if channel not in {"Web", "Email", "Chat"}:
        raise ValueError("Invalid support channel")
    if channel == "Email" and (not subject or not subject.strip()):
        raise ValueError("Email subject is required")
    if channel != "Email":
        subject = None

    customer = get_customer_details(customer_id)

    if not customer.get("success"):
        raise ValueError("Invalid customer ID")

    ticket = create_ticket_immediately(
        customer_id,
        message,
        channel,
        subject.strip() if subject else None,
    )

    conversation = [{
        "role": "user",
        "content": message,
    }]

    schedule_ticket_processing(
        ticket["ticket_id"],
        customer_id,
        message,
        conversation,
    )

    return ticket
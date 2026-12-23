from contextlib import closing
import os

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import requests
 
from api_schemas import (
    TicketCreate,
    ApprovalReview,
    RegisterRequest,
    LoginRequest,
    TicketFollowUp,
    SupportResponse,
)

from database import get_connection

from customer_support_service import (
    submit_ticket,
    schedule_ticket_processing,
    recover_interrupted_processing,
)

from ticket_service import (
    get_ticket,
    list_tickets,
    get_audit_logs,
    get_ticket_messages,
    add_ticket_message,
    transition_ticket,
    write_audit,
)

from approval_service import (
    list_approvals,
    list_pending_approvals,
    review_request
)

from llm_client import BASE_URL, MODEL
from constants import CATEGORY_DEPARTMENT
from auth import (
    authenticate_user,
    create_session,
    get_current_user,
    register_customer,
    revoke_token,
)
from support_tools import get_customer_orders
from seed_database import seed_database


app = FastAPI(
    title="Intelligent Customer Support System",
    description=(
        "AI-powered customer support using "
        "Qwen3, LangGraph and native tool calling."
    ),
    version="1.0.0"
)

frontend_origins = [
    origin.strip()
    for origin in os.getenv("FRONTEND_ORIGINS", "").split(",")
    if origin.strip()
]
frontend_origins.extend([
    "http://127.0.0.1:5173",
    "http://localhost:5173",
])

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(dict.fromkeys(frontend_origins)),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup_database():
    seed_database()
    recover_interrupted_processing()


def require_role(user, allowed_roles):
    if user["role"] not in allowed_roles:
        raise HTTPException(
            status_code=403,
            detail="Insufficient permissions",
        )


def public_user(user):
    return {
        "user_id": user["user_id"],
        "email": user["email"],
        "role": user["role"],
        "display_name": user["display_name"],
        "customer_id": user.get("customer_id"),
        "department": user.get("department"),
    }


@app.post("/auth/register", status_code=201)
def register(payload: RegisterRequest):
    try:
        user = register_customer(
            payload.email,
            payload.password,
            payload.display_name,
        )
        token = create_session(user["user_id"])
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": public_user(user),
        }
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.post("/auth/login")
def login(payload: LoginRequest):
    try:
        user = authenticate_user(payload.email, payload.password)
    except ValueError as error:
        raise HTTPException(status_code=401, detail=str(error))

    token = create_session(user["user_id"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": public_user(user),
    }


@app.get("/auth/me")
def me(user=Depends(get_current_user)):
    return {"user": public_user(user)}


@app.post("/auth/logout")
def logout(
    user=Depends(get_current_user),
    authorization: str = Header(None),
):
    if authorization and authorization.lower().startswith("bearer "):
        revoke_token(authorization.split(" ", 1)[1].strip())
    return {"status": "logged_out"}


@app.get("/orders")
def fetch_customer_orders(user=Depends(get_current_user)):
    require_role(user, {"CUSTOMER"})
    result = get_customer_orders(user["customer_id"])
    return result["data"]


@app.get("/")
def home():

    return {
        "application": "Intelligent Customer Support System",
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/health")
def health_check():

    database_status = "unavailable"
    ollama_status = "unavailable"

    try:

        with closing(get_connection()) as connection:

            connection.execute("SELECT 1")

        database_status = "connected"

    except Exception:
        pass

    try:

        response = requests.get(
            f"{BASE_URL}/api/tags",
            timeout=5
        )

        response.raise_for_status()

        models = response.json().get("models", [])

        if any(
            model.get("name") == MODEL
            for model in models
        ):
            ollama_status = "connected"

        else:
            ollama_status = "model_not_available"

    except Exception:
        pass

    healthy = (
        database_status == "connected"
        and ollama_status == "connected"
    )

    return {
        "status": "healthy" if healthy else "degraded",
        "database": database_status,
        "ollama": ollama_status,
        "model": MODEL
    }


@app.post("/tickets", status_code=201)
def create_ticket(
    payload: TicketCreate,
    user=Depends(get_current_user),
):
    require_role(user, {"CUSTOMER"})

    if payload.channel == "Email" and not payload.subject:
        raise HTTPException(
            status_code=422,
            detail="Email subject is required",
        )

    try:
        return submit_ticket(
            customer_id=user["customer_id"],
            message=payload.message,
            channel=payload.channel,
            subject=payload.subject,
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:

        raise HTTPException(
            status_code=500,
            detail="Ticket processing failed"
        )


@app.get("/tickets")
def fetch_all_tickets(
    status: str = None,
    category: str = None,
    priority: str = None,
    channel: str = None,
    user=Depends(get_current_user),
):
    require_role(
        user,
        {"CUSTOMER", "SUPPORT_AGENT", "MANAGER"},
    )

    if user["role"] == "CUSTOMER":
        tickets = list_tickets(customer_id=user["customer_id"])
    elif user["role"] == "SUPPORT_AGENT":
        tickets = list_tickets(department=user["department"])
    else:
        tickets = list_tickets()

    if status:
        tickets = [
            ticket for ticket in tickets
            if ticket.get("status") == status.upper()
        ]
    if category:
        tickets = [
            ticket for ticket in tickets
            if (ticket.get("category") or "").upper()
            == category.upper()
        ]
    if priority:
        tickets = [
            ticket for ticket in tickets
            if (ticket.get("priority") or "").upper()
            == priority.upper()
        ]
    if channel:
        tickets = [
            ticket for ticket in tickets
            if (ticket.get("channel") or "Web").upper()
            == channel.upper()
        ]

    return {
        "total": len(tickets),
        "tickets": tickets
    }


@app.get("/tickets/{ticket_id}")
def fetch_ticket(
    ticket_id: int,
    user=Depends(get_current_user),
):
    require_role(
        user,
        {"CUSTOMER", "SUPPORT_AGENT", "MANAGER"},
    )

    if user["role"] == "CUSTOMER":
        ticket = get_ticket(
            ticket_id,
            customer_id=user["customer_id"],
        )
    elif user["role"] == "SUPPORT_AGENT":
        ticket = get_ticket(
            ticket_id,
            department=user["department"],
        )
    else:
        ticket = get_ticket(ticket_id)

    if not ticket:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found or access denied"
        )

    include_internal = user["role"] in {"SUPPORT_AGENT", "MANAGER"}
    result = dict(ticket)
    result["messages"] = get_ticket_messages(
        ticket_id,
        include_internal=include_internal,
    )
    if user["role"] == "CUSTOMER":
        result.pop("internal_tool_results", None)
        result.pop("ai_recommendation", None)
        result.pop("processing_owner", None)
        result.pop("processing_error", None)
    return result


@app.post("/tickets/{ticket_id}/messages", status_code=201)
def add_customer_followup(
    ticket_id: int,
    payload: TicketFollowUp,
    user=Depends(get_current_user),
):
    require_role(user, {"CUSTOMER"})
    ticket = get_ticket(
        ticket_id,
        customer_id=user["customer_id"],
    )
    if not ticket:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found or access denied",
        )

    add_ticket_message(
        ticket_id,
        "CUSTOMER",
        payload.message.strip(),
        "CUSTOMER_VISIBLE",
    )

    if ticket["status"] in {
        "PENDING_APPROVAL",
        "APPROVED_FOR_PROCESSING",
        "REJECTED",
    }:
        return {
            "ticket_id": ticket_id,
            "status": ticket["status"],
            "message": "Follow-up added. Sensitive action status is unchanged.",
        }

    with closing(get_connection()) as connection:
        with connection:
            row = connection.execute(
                "SELECT status FROM tickets WHERE ticket_id = ?",
                (ticket_id,),
            ).fetchone()
            try:
                transition_ticket(
                    connection,
                    ticket_id,
                    "PROCESSING",
                )
            except ValueError:
                pass

    conversation_rows = get_ticket_messages(
        ticket_id,
        include_internal=False,
    )
    conversation = [
        {
            "role": (
                "user"
                if row["sender_role"] == "CUSTOMER"
                else "assistant"
            ),
            "content": row["message"],
        }
        for row in conversation_rows[-20:]
    ]
    schedule_ticket_processing(
        ticket_id,
        user["customer_id"],
        payload.message,
        conversation,
    )

    return {
        "ticket_id": ticket_id,
        "status": "PROCESSING",
    }


@app.post("/tickets/{ticket_id}/support-response", status_code=201)
def add_support_response(
    ticket_id: int,
    payload: SupportResponse,
    user=Depends(get_current_user),
):
    require_role(user, {"SUPPORT_AGENT", "MANAGER"})
    if user["role"] == "SUPPORT_AGENT":
        ticket = get_ticket(
            ticket_id,
            department=user["department"],
        )
    else:
        ticket = get_ticket(ticket_id)
    if not ticket:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found or access denied",
        )

    message = payload.message.strip() if payload.message else None
    if payload.status != "RESOLVED" and not message:
        raise HTTPException(
            status_code=422,
            detail="A customer-facing message is required",
        )

    with closing(get_connection()) as connection:
        with connection:
            transition_ticket(
                connection,
                ticket_id,
                payload.status,
            )
            if message:
                connection.execute(
                    """
                    UPDATE tickets
                    SET response = ?,
                        manual_decision = 1,
                        processing_owner = NULL,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE ticket_id = ?
                    """,
                    (message, ticket_id),
                )
                connection.execute(
                    """
                    INSERT INTO ticket_messages (
                        ticket_id, sender_role, visibility, message
                    )
                    VALUES (?, 'SUPPORT_AGENT', 'CUSTOMER_VISIBLE', ?)
                    """,
                    (ticket_id, message),
                )
            else:
                connection.execute(
                    """
                    UPDATE tickets
                    SET manual_decision = 1,
                        processing_owner = NULL,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE ticket_id = ?
                    """,
                    (ticket_id,),
                )
            write_audit(
                connection,
                ticket_id,
                (
                    "TICKET_RESOLVED"
                    if payload.status == "RESOLVED"
                    else "MANUAL_SUPPORT_RESPONSE"
                ),
                {
                    "actor": user["display_name"],
                    "status": payload.status,
                },
            )

    return {
        "ticket_id": ticket_id,
        "status": payload.status,
    }


@app.get("/tickets/{ticket_id}/audit")
def fetch_audit_logs(
    ticket_id: int,
    user=Depends(get_current_user),
):
    require_role(user, {"MANAGER"})

    logs = get_audit_logs(ticket_id)

    return {
        "ticket_id": ticket_id,
        "total": len(logs),
        "logs": logs
    }


@app.get("/approvals")
def fetch_pending_approvals(
    status: str = None,
    user=Depends(get_current_user),
):
    require_role(user, {"MANAGER"})

    normalized = status.upper() if status else "PENDING_APPROVAL"
    if normalized == "ALL":
        approvals = list_approvals()
    elif normalized in {"PENDING_APPROVAL", "APPROVED", "REJECTED"}:
        approvals = list_approvals(normalized)
    else:
        raise HTTPException(
            status_code=400,
            detail="Invalid approval status",
        )

    return {
        "total": len(approvals),
        "approvals": approvals
    }


@app.post("/approvals/{request_id}/review")
def review_approval(
    request_id: int,
    payload: ApprovalReview,
    user=Depends(get_current_user),
):
    require_role(user, {"MANAGER"})

    try:
        return review_request(
            request_id=request_id,
            decision=payload.decision,
            reviewer=user["display_name"],
            reason=payload.reason
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:

        raise HTTPException(
            status_code=500,
            detail="Approval review failed"
        )


@app.get("/dashboard")
def dashboard(user=Depends(get_current_user)):
    require_role(user, {"MANAGER"})

    with closing(get_connection()) as connection:

        total = connection.execute(
            "SELECT COUNT(*) FROM tickets"
        ).fetchone()[0]

        status_rows = connection.execute(
            """
            SELECT status, COUNT(*) AS count
            FROM tickets
            GROUP BY status
            """
        ).fetchall()

        priority_rows = connection.execute(
            """
            SELECT priority, COUNT(*) AS count
            FROM tickets
            GROUP BY priority
            """
        ).fetchall()

        department_rows = connection.execute(
            """
            SELECT department, COUNT(*) AS count
            FROM tickets
            GROUP BY department
            """
        ).fetchall()

        channel_rows = connection.execute(
            """
            SELECT channel, COUNT(*) AS count
            FROM tickets
            GROUP BY channel
            """
        ).fetchall()

        pending = connection.execute(
            """
            SELECT COUNT(*)
            FROM action_requests
            WHERE status = 'PENDING_APPROVAL'
            """
        ).fetchone()[0]

    return {
        "total_tickets": total,
        "pending_approvals": pending,
        "status_distribution": {
            row["status"]: row["count"]
            for row in status_rows
        },
        "priority_distribution": {
            row["priority"]: row["count"]
            for row in priority_rows
        },
        "department_distribution": {
            department: next(
                (
                    row["count"]
                    for row in department_rows
                    if row["department"] == department
                ),
                0,
            )
            for department in set(CATEGORY_DEPARTMENT.values())
        },
        "channel_distribution": {
            row["channel"] or "Web": row["count"]
            for row in channel_rows
        },
    }
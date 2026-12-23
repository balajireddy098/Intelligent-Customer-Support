from typing import Literal
from pydantic import BaseModel, Field, field_validator
from constants import INTENT_CATEGORY


class Entities(BaseModel):
    order_id: str | None = None
    customer_id: str | None = None
    payment_id: str | None = None
    refund_id: str | None = None
    invoice_id: str | None = None


class LLMClassification(BaseModel):

    intent: str

    sentiment: Literal[
        "POSITIVE",
        "NEUTRAL",
        "NEGATIVE"
    ]

    entities: Entities = Field(
        default_factory=Entities
    )

    scope: Literal[
        "SUPPORTED",
        "HUMAN_SUPPORT",
        "OUT_OF_SCOPE"
    ] = "HUMAN_SUPPORT"

    request_type: Literal[
        "GUIDANCE",
        "ACTION"
    ] = "ACTION"

    @field_validator("intent", mode="before")
    @classmethod
    def validate_intent(cls, value):

        value = str(value).strip().lower()

        if value not in INTENT_CATEGORY and value != "unknown":
            raise ValueError("Unsupported intent")

        return value

    @field_validator("sentiment", mode="before")
    @classmethod
    def normalize_sentiment(cls, value):
        return str(value).strip().upper()


class TicketClassification(BaseModel):

    category: str
    intent: str

    priority: Literal[
        "LOW",
        "MEDIUM",
        "HIGH",
        "CRITICAL"
    ]

    department: str

    sentiment: Literal[
        "POSITIVE",
        "NEUTRAL",
        "NEGATIVE"
    ]

    entities: Entities
    scope: Literal[
        "SUPPORTED",
        "HUMAN_SUPPORT",
        "OUT_OF_SCOPE"
    ]
    request_type: Literal[
        "GUIDANCE",
        "ACTION"
    ]
    security_risk: bool = False
    security_department: str | None = None

    requires_human_approval: bool
    requires_escalation: bool
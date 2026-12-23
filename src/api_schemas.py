from typing import Literal
from pydantic import BaseModel, Field


class TicketCreate(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=4000
    )

    channel: Literal["Web", "Email", "Chat"] = "Web"
    subject: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
    )


class ApprovalReview(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]
    reason: str = Field(
        min_length=1,
        max_length=1000
    )


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=100)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class TicketFollowUp(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class SupportResponse(BaseModel):
    message: str | None = Field(
        default=None,
        min_length=1,
        max_length=4000,
    )
    status: Literal[
        "AWAITING_INFORMATION",
        "ANSWERED",
        "ESCALATED",
        "RESOLVED",
    ]
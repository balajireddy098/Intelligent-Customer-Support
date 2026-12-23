import re

from constants import (
    INTENT_CATEGORY,
    CATEGORY_DEPARTMENT,
    APPROVAL_REQUIRED,
    HIGH_PRIORITY_INTENTS,
    LOW_PRIORITY_INTENTS
)


def get_category(intent):
    return INTENT_CATEGORY.get(intent, "UNKNOWN")


def get_department(category):
    return CATEGORY_DEPARTMENT.get(
        category,
        "Customer Support"
    )


def get_priority(message, intent):

    critical_patterns = [
        r"\bunauthorized transaction\b",
        r"\bunauthorized charge\b",
        r"\bfraud\b",
        r"\baccount hacked\b",
        r"\baccount compromised\b",
        r"\bidentity theft\b"
    ]

    message = message.lower()

    if any(
        re.search(pattern, message)
        for pattern in critical_patterns
    ):
        return "CRITICAL"

    if intent in HIGH_PRIORITY_INTENTS:
        return "HIGH"

    if intent in LOW_PRIORITY_INTENTS:
        return "LOW"

    return "MEDIUM"


def needs_approval(intent, request_type="ACTION"):
    return (
        request_type == "ACTION"
        and intent in APPROVAL_REQUIRED
    )


def needs_escalation(intent, priority):

    return (
        priority == "CRITICAL"
        or intent == "contact_human_agent"
        or intent == "unknown"
    )
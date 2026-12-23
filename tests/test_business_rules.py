import pytest

from business_rules import (
    get_category,
    get_department,
    get_priority,
    needs_approval,
    needs_escalation
)


@pytest.mark.parametrize(
    "intent, expected",
    [
        ("track_order", "ORDER"),
        ("cancel_order", "ORDER"),
        ("get_refund", "REFUND"),
        ("payment_issue", "PAYMENT"),
        ("recover_password", "ACCOUNT"),
        ("unknown", "UNKNOWN")
    ]
)
def test_category(intent, expected):

    assert get_category(intent) == expected


@pytest.mark.parametrize(
    "category, expected",
    [
        ("ORDER", "Order Management"),
        ("PAYMENT", "Finance and Billing"),
        ("REFUND", "Finance and Billing"),
        ("ACCOUNT", "Account Support"),
        ("UNKNOWN", "Customer Support")
    ]
)
def test_department(category, expected):

    assert get_department(category) == expected


@pytest.mark.parametrize(
    "message, intent, expected",
    [
        (
            "Unauthorized transaction",
            "payment_issue",
            "CRITICAL"
        ),
        (
            "Where is my order?",
            "track_order",
            "MEDIUM"
        ),
        (
            "What payment methods are accepted?",
            "check_payment_methods",
            "LOW"
        ),
        (
            "Connect me to a human agent",
            "contact_human_agent",
            "HIGH"
        )
    ]
)
def test_priority(message, intent, expected):

    assert get_priority(message, intent) == expected


@pytest.mark.parametrize(
    "intent, expected",
    [
        ("cancel_order", True),
        ("get_refund", True),
        ("delete_account", True),
        ("track_order", False),
        ("check_payment_methods", False)
    ]
)
def test_approval(intent, expected):

    assert needs_approval(intent) == expected


@pytest.mark.parametrize(
    "intent, priority, expected",
    [
        ("payment_issue", "CRITICAL", True),
        ("contact_human_agent", "HIGH", True),
        ("unknown", "MEDIUM", True),
        ("track_order", "MEDIUM", False)
    ]
)
def test_escalation(intent, priority, expected):

    assert needs_escalation(intent, priority) == expected
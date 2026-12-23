import pytest

from eligibility_tools import (
    check_cancellation_eligibility,
    check_refund_eligibility
)


@pytest.mark.parametrize(
    "order_id, customer_id, expected",
    [
        ("ORD1002", "CUST1002", True),
        ("ORD1001", "CUST1001", False),
        ("ORD1005", "CUST1001", True),
        ("ORD1004", "CUST1004", False)
    ]
)
def test_cancellation(order_id, customer_id, expected):

    result = check_cancellation_eligibility(
        order_id,
        customer_id
    )

    assert result["success"] is True
    assert result["eligible"] == expected


def test_unauthorized_cancellation():

    result = check_cancellation_eligibility(
        "ORD1002",
        "CUST1001"
    )

    assert result["success"] is False


@pytest.mark.parametrize(
    "reference_date, expected",
    [
        ("2026-12-20", True),
        ("2026-12-21", True),
        ("2026-12-25", False)
    ]
)
def test_refund_window(reference_date, expected):

    result = check_refund_eligibility(
        "ORD1003",
        "CUST1003",
        reference_date=reference_date
    )

    assert result["success"] is True
    assert result["eligible"] == expected


def test_unauthorized_refund():

    result = check_refund_eligibility(
        "ORD1003",
        "CUST1001",
        reference_date="2026-12-20"
    )

    assert result["success"] is False


def test_existing_refund():

    result = check_refund_eligibility(
        "ORD1004",
        "CUST1004",
        reference_date="2026-12-20"
    )

    assert result["eligible"] is False
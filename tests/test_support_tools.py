from support_tools import (
    get_customer_details,
    get_order_details,
    get_payment_status,
    get_refund_status
)

from knowledge_tools import get_policy


def test_valid_customer():

    result = get_customer_details("CUST1001")

    assert result["success"] is True


def test_invalid_customer():

    result = get_customer_details("INVALID")

    assert result["success"] is False


def test_order_tracking():

    result = get_order_details(
        "ORD1001",
        "CUST1001"
    )

    assert result["success"] is True
    assert result["data"]["status"] == "SHIPPED"


def test_unauthorized_order():

    result = get_order_details(
        "ORD1001",
        "CUST1002"
    )

    assert result["success"] is False


def test_nonexistent_order():

    result = get_order_details(
        "ORD9999",
        "CUST1001"
    )

    assert result["success"] is False


def test_successful_payment():

    result = get_payment_status(
        "ORD1001",
        "CUST1001"
    )

    assert result["success"] is True
    assert result["data"]["status"] == "SUCCESS"


def test_failed_payment():

    result = get_payment_status(
        "ORD1005",
        "CUST1001"
    )

    assert result["success"] is True
    assert result["data"]["status"] == "FAILED"


def test_unauthorized_payment():

    result = get_payment_status(
        "ORD1001",
        "CUST1002"
    )

    assert result["success"] is False


def test_refund_tracking():

    result = get_refund_status(
        "ORD1004",
        "CUST1004"
    )

    assert result["success"] is True
    assert result["data"]["status"] == "PROCESSING"


def test_unauthorized_refund():

    result = get_refund_status(
        "ORD1004",
        "CUST1001"
    )

    assert result["success"] is False


def test_refund_policy():

    result = get_policy("refund")

    assert result["success"] is True
    assert result["data"]["return_window_days"] == 7


def test_invalid_policy():

    result = get_policy("invalid_topic")

    assert result["success"] is False
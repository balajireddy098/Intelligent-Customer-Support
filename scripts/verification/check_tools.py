"""Verified business-tool behavior checks."""

import json

from support_tools import (
    get_customer_details,
    get_order_details,
    get_payment_status,
    get_refund_status
)

from knowledge_tools import get_policy


test_cases = [
    (
        "Valid customer lookup",
        lambda: get_customer_details("CUST1001"),
        True
    ),
    (
        "Valid order lookup",
        lambda: get_order_details(
            "ORD1001", "CUST1001"
        ),
        True
    ),
    (
        "Unauthorized order lookup",
        lambda: get_order_details(
            "ORD1001", "CUST1002"
        ),
        False
    ),
    (
        "Nonexistent order",
        lambda: get_order_details(
            "ORD9999", "CUST1001"
        ),
        False
    ),
    (
        "Successful payment lookup",
        lambda: get_payment_status(
            "ORD1001", "CUST1001"
        ),
        True
    ),
    (
        "Failed payment lookup",
        lambda: get_payment_status(
            "ORD1005", "CUST1001"
        ),
        True
    ),
    (
        "Unauthorized payment lookup",
        lambda: get_payment_status(
            "ORD1001", "CUST1002"
        ),
        False
    ),
    (
        "Existing refund lookup",
        lambda: get_refund_status(
            "ORD1004", "CUST1004"
        ),
        True
    ),
    (
        "Unauthorized refund lookup",
        lambda: get_refund_status(
            "ORD1004", "CUST1001"
        ),
        False
    ),
    (
        "Refund policy lookup",
        lambda: get_policy("refund"),
        True
    ),
    (
        "Cancellation policy lookup",
        lambda: get_policy("cancellation"),
        True
    ),
    (
        "Unknown policy lookup",
        lambda: get_policy("unknown_policy"),
        False
    )
]


passed = 0

for name, tool, expected in test_cases:

    print("\n" + "=" * 50)
    print("Test:", name)

    result = tool()

    print(json.dumps(result, indent=4))

    correct = result["success"] == expected

    if correct:
        passed += 1

    print("Result:", "PASS" if correct else "FAIL")


print("\n" + "=" * 50)
print("Total tests:", len(test_cases))
print("Passed:", passed)
print("Failed:", len(test_cases) - passed)
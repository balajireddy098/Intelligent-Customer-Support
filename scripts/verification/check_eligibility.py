"""Eligibility tool verification against synthetic database records."""

import json

from eligibility_tools import (
    check_cancellation_eligibility,
    check_refund_eligibility
)


test_cases = [
    (
        "Cancel processing order",
        lambda: check_cancellation_eligibility(
            "ORD1002", "CUST1002"
        ),
        True, True
    ),
    (
        "Cancel shipped order",
        lambda: check_cancellation_eligibility(
            "ORD1001", "CUST1001"
        ),
        True, False
    ),
    (
        "Cancel payment pending order",
        lambda: check_cancellation_eligibility(
            "ORD1005", "CUST1001"
        ),
        True, True
    ),
    (
        "Cancel already cancelled order",
        lambda: check_cancellation_eligibility(
            "ORD1004", "CUST1004"
        ),
        True, False
    ),
    (
        "Unauthorized cancellation",
        lambda: check_cancellation_eligibility(
            "ORD1002", "CUST1001"
        ),
        False, None
    ),
    (
        "Refund within return window",
        lambda: check_refund_eligibility(
            "ORD1003",
            "CUST1003",
            "2026-12-20"
        ),
        True, True
    ),
    (
        "Refund on return window boundary",
        lambda: check_refund_eligibility(
            "ORD1003",
            "CUST1003",
            "2026-12-21"
        ),
        True, True
    ),
    (
        "Refund after return window",
        lambda: check_refund_eligibility(
            "ORD1003",
            "CUST1003",
            "2026-12-25"
        ),
        True, False
    ),
    (
        "Refund for shipped order",
        lambda: check_refund_eligibility(
            "ORD1001",
            "CUST1001",
            "2026-12-20"
        ),
        True, False
    ),
    (
        "Existing refund",
        lambda: check_refund_eligibility(
            "ORD1004",
            "CUST1004",
            "2026-12-20"
        ),
        True, False
    ),
    (
        "Unauthorized refund request",
        lambda: check_refund_eligibility(
            "ORD1003",
            "CUST1001",
            "2026-12-20"
        ),
        False, None
    ),
    (
        "Invalid reference date",
        lambda: check_refund_eligibility(
            "ORD1003",
            "CUST1003",
            "invalid-date"
        ),
        False, None
    )
]


passed = 0

for name, tool, expected_success, expected_eligible in test_cases:

    print("\n" + "=" * 50)
    print("Test:", name)

    result = tool()

    print(json.dumps(result, indent=4))

    correct = (
        result["success"] == expected_success
        and result.get("eligible") == expected_eligible
    )

    if expected_eligible is True:

        correct = (
            correct
            and result.get("requires_human_approval") is True
        )

    if correct:
        passed += 1

    print("Result:", "PASS" if correct else "FAIL")


print("\n" + "=" * 50)
print("Total tests:", len(test_cases))
print("Passed:", passed)
print("Failed:", len(test_cases) - passed)
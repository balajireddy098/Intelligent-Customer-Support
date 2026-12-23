"""Live support-agent workflow verification."""

import json
import time

from support_agent import run_support_agent


test_cases = [
    (
        "CUST1001",
        "Where is my order ORD1001?"
    ),
    (
        "CUST1002",
        "I want to cancel order ORD1002."
    ),
    (
        "CUST1001",
        "Where is my order?"
    ),
    (
        "CUST1001",
        "There is an unauthorized transaction "
        "on my account."
    )
]


for customer_id, message in test_cases:

    print("\n" + "=" * 60)
    print("Customer:", customer_id)
    print("Request:", message)

    start = time.perf_counter()

    result = run_support_agent(
        customer_id,
        message
    )

    print("\nClassification:")
    print(json.dumps(
        result["classification"],
        indent=4
    ))

    print("\nTool results:")
    print(json.dumps(
        result.get("tool_results", []),
        indent=4
    ))

    print("\nFinal response:")
    print(result["response"])

    print("\nStatus:", result["status"])
    print("Agent steps:", result["steps"])

    print(
        f"Response time: "
        f"{time.perf_counter() - start:.2f} seconds"
    )
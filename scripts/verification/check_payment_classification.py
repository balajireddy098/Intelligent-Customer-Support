"""Live payment classification verification."""

from classifier import classify_ticket

test_cases = [
    (
        "Someone made an unauthorized transaction "
        "using my account.",
        "payment_issue"
    ),
    (
        "My card was charged twice for the same order.",
        "payment_issue"
    ),
    (
        "My payment failed but money was deducted.",
        "payment_issue"
    ),
    (
        "I am unhappy with your customer service.",
        "complaint"
    ),
    (
        "What payment methods do you accept?",
        "check_payment_methods"
    )
]

passed = 0

for message, expected_intent in test_cases:

    result = classify_ticket(message)

    correct = result.intent == expected_intent

    if correct:
        passed += 1

    print("\nCustomer:", message)
    print("Expected:", expected_intent)
    print("Predicted:", result.intent)
    print("Department:", result.department)
    print("Priority:", result.priority)
    print("Escalation:", result.requires_escalation)
    print("Result:", "PASS" if correct else "FAIL")

print("\nTotal tests:", len(test_cases))
print("Passed:", passed)
print("Failed:", len(test_cases) - passed)

print(
    f"Accuracy: {passed / len(test_cases) * 100:.2f}%"
)
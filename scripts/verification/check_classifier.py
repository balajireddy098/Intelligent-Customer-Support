"""Live Ollama classifier verification."""

import time
from classifier import classify_ticket


test_messages = [
    "Where is my order ORD1001?",

    "I want to cancel my order ORD1002.",

    "I received a defective smartphone. "
    "I want a refund for ORD1003.",

    "What payment methods do you accept?",

    "Someone made an unauthorized transaction "
    "using my account.",

    "I forgot my password.",

    "I am frustrated. Connect me to a human agent.",

    "What is the capital of France?"
]


total_start = time.perf_counter()

for index, message in enumerate(test_messages, start=1):

    start = time.perf_counter()

    result = classify_ticket(message)

    elapsed = time.perf_counter() - start

    print("\n" + "=" * 60)

    print(f"Test Case {index}")
    print("Customer:", message)

    print("\nClassification:")
    print(result.model_dump_json(indent=4))

    print(f"\nResponse time: {elapsed:.2f} seconds")


total_time = time.perf_counter() - total_start

print("\n" + "=" * 60)

print("Total test cases:", len(test_messages))

print(f"Total time: {total_time:.2f} seconds")

print(
    f"Average response time: "
    f"{total_time / len(test_messages):.2f} seconds"
)
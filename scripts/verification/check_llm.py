"""Live Ollama chat verification."""

import json
import time
from llm_client import chat_with_llm


messages = [
    {
        "role": "system",
        "content": (
            "You are a customer support assistant. "
            "Return only valid JSON. "
            "Do not include explanations."
        )
    },
    {
        "role": "user",
        "content": (
            "Classify this request: "
            "I want to cancel my order ORD1002. "
            "Use category ORDER, intent cancel_order, "
            "priority MEDIUM, department Order Management. "
            "Determine sentiment and extract order_id."
        )
    }
]

start_time = time.perf_counter()

response = chat_with_llm(
    messages,
    response_format="json"
)

elapsed_time = time.perf_counter() - start_time

print("\nRaw LLM Response:")
print(response)

try:
    result = json.loads(response)

    print("\nParsed JSON:")
    print(json.dumps(result, indent=4))

    print("\nJSON validation: PASSED")

except json.JSONDecodeError:
    print("\nJSON validation: FAILED")

print(f"\nResponse time: {elapsed_time:.2f} seconds")
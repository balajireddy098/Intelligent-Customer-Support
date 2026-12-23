"""Minimal LangGraph execution verification."""

from typing import TypedDict
from langgraph.graph import StateGraph, START, END


class TestState(TypedDict):
    message: str
    response: str


def process_message(state: TestState):
    return {
        "response": f"Received: {state['message']}"
    }


builder = StateGraph(TestState)

builder.add_node("process_message", process_message)

builder.add_edge(START, "process_message")
builder.add_edge("process_message", END)

graph = builder.compile()

result = graph.invoke({
    "message": "Where is my order?"
})

print("Graph execution result:")
print(result)

assert result["response"] == "Received: Where is my order?"

print("\nLangGraph execution: PASSED")
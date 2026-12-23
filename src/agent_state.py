from typing import TypedDict, Any


class AgentState(TypedDict, total=False):

    customer_id: str
    message: str
    context_message: str

    classification: dict[str, Any]

    messages: list[dict]
    pending_calls: list[dict]
    tool_results: list[dict]
    executed_calls: list[str]

    steps: int
    max_steps: int

    response: str
    status: str
    error: str
    internal_recommendation: str
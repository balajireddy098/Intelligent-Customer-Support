from langgraph.graph import StateGraph, START, END

from agent_state import AgentState

from agent_nodes import (
    SYSTEM_PROMPT,
    classify_node,
    route_after_classification,
    clarification_node,
    escalation_node,
    scope_node,
    guidance_node,
    deterministic_node,
    agent_node,
    tool_node,
    route_after_agent,
    route_after_tools,
    finalize_node
)


builder = StateGraph(AgentState)

builder.add_node("classify", classify_node)
builder.add_node("clarify", clarification_node)
builder.add_node("escalate", escalation_node)
builder.add_node("scope", scope_node)
builder.add_node("guidance", guidance_node)
builder.add_node("deterministic", deterministic_node)
builder.add_node("agent", agent_node)
builder.add_node("tools", tool_node)
builder.add_node("finalize", finalize_node)

builder.add_edge(START, "classify")

builder.add_conditional_edges(
    "classify",
    route_after_classification,
    {
        "clarify": "clarify",
        "escalate": "escalate",
        "scope": "scope",
        "guidance": "guidance",
        "deterministic": "deterministic",
        "agent": "agent"
    }
)

builder.add_conditional_edges(
    "agent",
    route_after_agent,
    {
        "tools": "tools",
        "finalize": "finalize",
        "finish": END
    }
)

builder.add_conditional_edges(
    "tools",
    route_after_tools,
    {
        "agent": "agent",
        "finalize": "finalize"
    }
)

builder.add_edge("clarify", END)
builder.add_edge("escalate", END)
builder.add_edge("scope", END)
builder.add_edge("guidance", END)
builder.add_edge("deterministic", END)
builder.add_edge("finalize", END)

support_graph = builder.compile()


def run_support_agent(
    customer_id: str,
    message: str,
    max_steps: int = 3,
    conversation=None,
):

    if not customer_id.strip():
        raise ValueError("Customer ID is required")

    if not message.strip():
        raise ValueError("Customer message is required")

    if not 1 <= max_steps <= 5:
        raise ValueError("max_steps must be between 1 and 5")

    context_message = "\n".join(
        item.get("content", "")
        for item in (conversation or [])
        if item.get("role") in {"user", "assistant"}
    )
    if context_message:
        context_message = f"{context_message}\n{message.strip()}"
    else:
        context_message = message.strip()

    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT
        }
    ]
    for item in (conversation or []):
        if item.get("role") in {"user", "assistant", "system"}:
            messages.append({
                "role": item["role"],
                "content": item["content"],
            })
    if not conversation:
        messages.append({
            "role": "user",
            "content": message.strip()
        })

    initial_state = {
        "customer_id": customer_id,
        "message": message.strip(),
        "context_message": context_message,
        "messages": messages,
        "pending_calls": [],
        "tool_results": [],
        "executed_calls": [],
        "steps": 0,
        "max_steps": max_steps,
        "status": "PROCESSING",
        "response": "",
        "error": ""
    }

    return support_graph.invoke(
        initial_state,
        config={"recursion_limit": 25}
    )
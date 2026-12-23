import re

from tool_registry import (
    TOOL_REGISTRY,
    TOOL_DEFINITIONS
)


def execute_tool(
    tool_name,
    arguments,
    customer_id,
    customer_message
):

    if tool_name not in TOOL_REGISTRY:
        return {
            "success": False,
            "error": "Unsupported tool"
        }

    if not isinstance(arguments, dict):
        return {
            "success": False,
            "error": "Invalid tool arguments"
        }

    definition = next(
        tool["function"]
        for tool in TOOL_DEFINITIONS
        if tool["function"]["name"] == tool_name
    )

    parameters = definition["parameters"]

    expected_keys = set(parameters["properties"])
    actual_keys = set(arguments)

    if actual_keys != expected_keys:
        return {
            "success": False,
            "error": "Missing or unexpected tool arguments"
        }

    arguments = arguments.copy()

    for key, value in arguments.items():

        if not isinstance(value, str) or not value.strip():
            return {
                "success": False,
                "error": f"Invalid argument: {key}"
            }

        allowed = parameters["properties"][key].get("enum")

        if allowed and value not in allowed:
            return {
                "success": False,
                "error": f"Unsupported value for {key}"
            }

    if "order_id" in arguments:

        order_id = arguments["order_id"].strip().upper()

        mentioned_ids = re.findall(
            r"\bORD\d+\b",
            customer_message.upper()
        )

        if order_id not in mentioned_ids:
            return {
                "success": False,
                "error": "Order ID not provided by customer"
            }

        arguments["order_id"] = order_id

    if tool_name != "get_policy":

        if not customer_id:
            return {
                "success": False,
                "error": "Customer identity required"
            }

        arguments["customer_id"] = customer_id

    try:

        return TOOL_REGISTRY[tool_name](**arguments)

    except Exception:

        return {
            "success": False,
            "error": "Tool execution failed"
        }
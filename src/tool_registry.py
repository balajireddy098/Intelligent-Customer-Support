from support_tools import (
    get_customer_details,
    get_customer_orders,
    get_order_details,
    get_payment_status,
    get_refund_status
)

from knowledge_tools import get_policy

from eligibility_tools import (
    check_cancellation_eligibility,
    check_refund_eligibility
)


TOOL_REGISTRY = {
    "get_customer_details": get_customer_details,
    "get_customer_orders": get_customer_orders,
    "get_order_details": get_order_details,
    "get_payment_status": get_payment_status,
    "get_refund_status": get_refund_status,
    "get_policy": get_policy,
    "check_cancellation_eligibility":
        check_cancellation_eligibility,
    "check_refund_eligibility":
        check_refund_eligibility
}


def define_tool(name, description, properties):

    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": list(properties.keys()),
                "additionalProperties": False
            }
        }
    }


ORDER_PARAMETER = {
    "order_id": {
        "type": "string",
        "description": (
            "Order identifier explicitly provided "
            "by the customer, such as ORD1001"
        )
    }
}


TOOL_DEFINITIONS = [

    define_tool(
        "get_customer_details",
        "Retrieve the current customer's account details.",
        {}
    ),

    define_tool(
        "get_customer_orders",
        "Retrieve only the authenticated customer's order references and products.",
        {}
    ),

    define_tool(
        "get_order_details",
        "Retrieve order status, product and delivery date.",
        ORDER_PARAMETER
    ),

    define_tool(
        "get_payment_status",
        "Retrieve payment status for an existing order.",
        ORDER_PARAMETER
    ),

    define_tool(
        "get_refund_status",
        "Track an existing refund for an order.",
        ORDER_PARAMETER
    ),

    define_tool(
        "get_policy",
        "Retrieve official company policy for a topic.",
        {
            "topic": {
                "type": "string",
                "enum": [
                    "refund",
                    "cancellation",
                    "delivery",
                    "payment",
                    "account",
                    "invoice",
                    "shipping_address",
                    "subscription",
                    "support",
                    "ordering"
                ]
            }
        }
    ),

    define_tool(
        "check_cancellation_eligibility",
        "Check whether an order is eligible for cancellation. "
        "Does not cancel the order.",
        ORDER_PARAMETER
    ),

    define_tool(
        "check_refund_eligibility",
        "Check preliminary refund eligibility. "
        "Does not issue a refund.",
        ORDER_PARAMETER
    )
]
from tool_executor import execute_tool


def test_valid_tool_execution():

    result = execute_tool(
        "get_order_details",
        {"order_id": "ORD1001"},
        "CUST1001",
        "Where is my order ORD1001?"
    )

    assert result["success"] is True


def test_unknown_tool():

    result = execute_tool(
        "delete_database",
        {},
        "CUST1001",
        "Delete database"
    )

    assert result["success"] is False


def test_invented_order_id():

    result = execute_tool(
        "get_order_details",
        {"order_id": "ORD1005"},
        "CUST1001",
        "Where is my order ORD1001?"
    )

    assert result["success"] is False


def test_missing_argument():

    result = execute_tool(
        "get_order_details",
        {},
        "CUST1001",
        "Where is my order ORD1001?"
    )

    assert result["success"] is False


def test_customer_identity_override():

    result = execute_tool(
        "get_order_details",
        {
            "order_id": "ORD1002",
            "customer_id": "CUST1002"
        },
        "CUST1001",
        "Where is order ORD1002?"
    )

    assert result["success"] is False


def test_unauthorized_order():

    result = execute_tool(
        "get_order_details",
        {"order_id": "ORD1002"},
        "CUST1001",
        "Where is order ORD1002?"
    )

    assert result["success"] is False
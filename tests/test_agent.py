from agent_nodes import (
    route_after_classification,
    clarification_node,
    escalation_node,
    finalize_node,
    agent_node,
    scope_node,
    deterministic_node,
    guidance_node,
    tool_definitions_for_intent,
    has_relevant_success
)
import classifier
import llm_client
from tool_executor import execute_tool


def test_escalation_routing():

    state = {
        "classification": {
            "intent": "payment_issue",
            "requires_escalation": True
        },
        "message": "Unauthorized transaction"
    }

    assert route_after_classification(state) == "escalate"


def test_missing_track_order_uses_customer_orders():

    state = {
        "classification": {
            "intent": "track_order",
            "requires_escalation": False
        },
        "message": "Where is my order?"
    }

    assert route_after_classification(state) == "deterministic"


def test_valid_order_routing():

    state = {
        "classification": {
            "intent": "track_order",
            "requires_escalation": False
        },
        "message": "Where is order ORD1001?"
    }

    assert route_after_classification(state) == "deterministic"


def test_clarification():

    result = clarification_node({})

    assert result["status"] == "AWAITING_INFORMATION"


def test_escalation():

    result = escalation_node({})

    assert result["status"] == "ESCALATED"


def test_step_limit():

    result = agent_node({
        "steps": 3,
        "max_steps": 3
    })

    assert result["status"] == "ESCALATED"
    assert result["pending_calls"] == []


def test_eligible_cancellation():

    state = {
        "classification": {
            "intent": "cancel_order",
            "requires_human_approval": True
        },
        "tool_results": [
            {
                "tool": "check_cancellation_eligibility",
                "result": {
                    "success": True,
                    "eligible": True
                }
            }
        ]
    }

    result = finalize_node(state)

    assert result["status"] == "PENDING_APPROVAL"


def test_ineligible_cancellation():

    state = {
        "classification": {
            "intent": "cancel_order",
            "requires_human_approval": True
        },
        "tool_results": [
            {
                "tool": "check_cancellation_eligibility",
                "result": {
                    "success": True,
                    "eligible": False,
                    "reason": "Order already shipped"
                }
            }
        ]
    }

    result = finalize_node(state)

    assert result["status"] == "ESCALATED"


def test_failed_tool():

    state = {
        "classification": {
            "intent": "track_order",
            "requires_human_approval": False
        },
        "tool_results": [
            {
                "tool": "get_order_details",
                "result": {
                    "success": False
                }
            }
        ]
    }

    result = finalize_node(state)

    assert result["status"] == "ESCALATED"


def test_unverified_eligibility():

    state = {
        "classification": {
            "intent": "cancel_order",
            "requires_human_approval": True
        },
        "tool_results": [
            {
                "tool": "get_policy",
                "result": {
                    "success": True
                }
            }
        ]
    }

    result = finalize_node(state)

    assert result["status"] == "ESCALATED"


def test_multiple_orders_require_customer_clarification():
    state = {
        "classification": {
            "intent": "track_order",
            "requires_human_approval": False,
        },
        "tool_results": [
            {
                "tool": "get_customer_orders",
                "result": {
                    "success": True,
                    "data": {
                        "orders": [
                            {"order_id": "ORD1001"},
                            {"order_id": "ORD1005"},
                        ]
                    },
                },
            }
        ],
    }

    result = finalize_node(state)

    assert result["status"] == "AWAITING_INFORMATION"
    assert "multiple orders" in result["response"].lower()


def test_scope_node_returns_customer_facing_out_of_scope_response():
    result = scope_node({})

    assert result["status"] == "ANSWERED"
    assert "customer support" in result["response"].lower()
    assert "unrelated" in result["response"].lower()


def test_out_of_scope_routes_without_escalation():
    state = {
        "classification": {
            "intent": "unknown",
            "scope": "OUT_OF_SCOPE",
            "requires_escalation": True,
        },
        "message": "What is the capital of France?",
    }

    assert route_after_classification(state) == "scope"


def test_intent_specific_tool_subset():
    names = {
        definition["function"]["name"]
        for definition in tool_definitions_for_intent("track_order")
    }

    assert names == {"get_customer_orders", "get_order_details"}
    assert tool_definitions_for_intent("complaint") == []


def test_unrelated_success_is_not_sufficient():
    state = {
        "classification": {
            "intent": "track_order",
        },
        "message": "Where is order ORD1001?",
        "tool_results": [
            {
                "tool": "get_policy",
                "result": {"success": True},
            }
        ],
    }

    assert has_relevant_success(state) is False


def test_sensitive_request_requires_explicit_current_target():
    state = {
        "classification": {
            "intent": "cancel_order",
            "requires_escalation": False,
        },
        "message": "Cancel it",
    }

    assert route_after_classification(state) == "clarify"


def test_context_message_allows_trusted_order_reference(monkeypatch):
    captured = {}

    def fake_execute(tool_name, arguments, customer_id, customer_message):
        captured["customer_message"] = customer_message
        return {"success": True}

    monkeypatch.setattr(
        "agent_nodes.execute_tool",
        fake_execute,
    )

    from agent_nodes import tool_node

    tool_node({
        "messages": [],
        "tool_results": [],
        "executed_calls": [],
        "pending_calls": [{
            "function": {
                "name": "get_order_details",
                "arguments": {"order_id": "ORD1001"},
            }
        }],
        "customer_id": "CUST1001",
        "message": "Where is it?",
        "context_message": "I asked about order ORD1001.\nWhere is it?",
    })

    assert "ORD1001" in captured["customer_message"]


def test_tool_argument_validation_rejects_unmentioned_order(monkeypatch):
    monkeypatch.setattr(
        "tool_executor.TOOL_REGISTRY",
        {
            "get_order_details": lambda **kwargs: {
                "success": True,
                "data": kwargs,
            }
        },
    )

    result = execute_tool(
        "get_order_details",
        {"order_id": "ORD9999"},
        "CUST1001",
        "Where is my order?",
    )

    assert result["success"] is False
    assert "not provided" in result["error"]


def test_classifier_mocked_out_of_scope_scope(monkeypatch):
    captured = {}

    def fake_chat(messages, response_format=None):
        captured["prompt"] = messages[0]["content"]
        return (
            '{"intent":"unknown","sentiment":"NEUTRAL","entities":{},'
            '"scope":"OUT_OF_SCOPE"}'
        )

    monkeypatch.setattr(classifier, "chat_with_llm", fake_chat)

    result = classifier.classify_ticket(
        "What is the capital of France?"
    )

    assert result.intent == "unknown"
    assert result.scope == "OUT_OF_SCOPE"
    assert "general knowledge" in captured["prompt"].lower()
    assert "refund" in captured["prompt"].lower()


def test_classifier_mocked_human_support_scope(monkeypatch):
    monkeypatch.setattr(
        classifier,
        "chat_with_llm",
        lambda *args, **kwargs: (
            '{"intent":"unknown","sentiment":"NEGATIVE","entities":{},'
            '"scope":"HUMAN_SUPPORT"}'
        ),
    )

    result = classifier.classify_ticket(
        "My account has an unsupported problem"
    )

    assert result.intent == "unknown"
    assert result.scope == "HUMAN_SUPPORT"
    assert result.department == "Customer Support"


def test_classifier_guidance_request_type_disables_approval(monkeypatch):
    monkeypatch.setattr(
        classifier,
        "chat_with_llm",
        lambda *args, **kwargs: (
            '{"intent":"place_order","sentiment":"NEUTRAL","entities":{},'
            '"scope":"HUMAN_SUPPORT","request_type":"GUIDANCE"}'
        ),
    )

    result = classifier.classify_ticket(
        "How can I place an order on your website?"
    )

    assert result.intent == "place_order"
    assert result.scope == "SUPPORTED"
    assert result.request_type == "GUIDANCE"
    assert result.requires_human_approval is False


def test_security_risk_detection_bypasses_llm(monkeypatch):
    monkeypatch.setattr(
        classifier,
        "chat_with_llm",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("LLM should not be called")
        ),
    )

    result = classifier.classify_ticket(
        "I think my account has been hacked. Please help me."
    )

    assert result.priority == "CRITICAL"
    assert result.department == "Account Support"
    assert result.security_risk is True
    assert result.requires_escalation is True


def test_payment_security_risk_routes_to_finance(monkeypatch):
    monkeypatch.setattr(
        classifier,
        "chat_with_llm",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("LLM should not be called")
        ),
    )

    result = classifier.classify_ticket(
        "There is a fraudulent charge on my card."
    )

    assert result.priority == "CRITICAL"
    assert result.department == "Finance and Billing"


def test_security_detection_avoids_negated_and_hypothetical_examples(
    monkeypatch,
):
    monkeypatch.setattr(
        classifier,
        "chat_with_llm",
        lambda *args, **kwargs: (
            '{"intent":"unknown","sentiment":"NEUTRAL","entities":{},'
            '"scope":"OUT_OF_SCOPE","request_type":"GUIDANCE"}'
        ),
    )

    negated = classifier.classify_ticket(
        "My account was not hacked."
    )
    hypothetical = classifier.classify_ticket(
        "What if my account was hacked?"
    )

    assert negated.security_risk is False
    assert hypothetical.security_risk is False


def test_classifier_malformed_structured_output_falls_back(monkeypatch):
    monkeypatch.setattr(
        classifier,
        "chat_with_llm",
        lambda *args, **kwargs: "not valid json",
    )

    result = classifier.classify_ticket("Please help")

    assert result.intent == "unknown"
    assert result.scope == "HUMAN_SUPPORT"
    assert result.requires_escalation is True


def test_classifier_extracts_explicit_order_identifier(monkeypatch):
    monkeypatch.setattr(
        classifier,
        "chat_with_llm",
        lambda *args, **kwargs: (
            '{"intent":"track_order","sentiment":"NEUTRAL","entities":{},'
            '"scope":"SUPPORTED","request_type":"ACTION"}'
        ),
    )

    result = classifier.classify_ticket(
        "Where is order ORD1003?"
    )

    assert result.entities.order_id == "ORD1003"


def test_guidance_routes_to_policy():
    state = {
        "classification": {
            "intent": "place_order",
            "request_type": "GUIDANCE",
            "requires_escalation": False,
        },
        "message": "How can I place an order?",
    }

    assert route_after_classification(state) == "guidance"


def test_guidance_node_returns_verified_policy(monkeypatch):
    monkeypatch.setattr(
        "agent_nodes.execute_tool",
        lambda *args: {
            "success": True,
            "topic": "ordering",
            "data": {
                "instructions": [
                    "Browse products.",
                    "Submit the order.",
                ],
                "actual_execution": "Demo only.",
            },
        },
    )

    result = guidance_node({
        "classification": {
            "intent": "place_order",
            "request_type": "GUIDANCE",
        },
        "customer_id": "CUST1001",
        "message": "How can I place an order?",
        "context_message": "How can I place an order?",
    })

    assert result["status"] == "ANSWERED"
    assert "Browse products" in result["response"]
    assert "Demo only" in result["response"]


def test_payment_verification_uses_factual_tool_result():
    result = finalize_node({
        "classification": {
            "intent": "payment_issue",
            "requires_human_approval": False,
        },
        "tool_results": [{
            "tool": "get_payment_status",
            "result": {
                "success": True,
                "data": {
                    "order_id": "ORD1003",
                    "status": "SUCCESS",
                    "amount": 25000,
                    "payment_method": "UPI",
                },
            },
        }],
    })

    assert result["status"] == "ANSWERED"
    assert "ORD1003" in result["response"]
    assert "SUCCESS" in result["response"]


def test_order_response_formats_inr_and_delivered_date():
    from agent_nodes import _order_response

    response = _order_response({
        "order_id": "ORD1003",
        "product": "Smartphone",
        "amount": 25000,
        "status": "DELIVERED",
        "delivery_date": "2026-12-14",
    })

    assert "₹25,000.00" in response
    assert "Delivered on 2026-12-14" in response
    assert "expected delivery" not in response.lower()


def test_ollama_request_disables_thinking_and_sets_keep_alive(monkeypatch):
    captured = {}

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"message": {"content": "ok"}}

    def fake_post(url, json, timeout):
        captured["url"] = url
        captured["json"] = json
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setattr(llm_client.requests, "post", fake_post)

    assert llm_client.chat_with_llm([{"role": "user", "content": "test"}]) == "ok"
    assert captured["json"]["think"] is False
    assert captured["json"]["keep_alive"] == "30m"


def test_ollama_connection_error_retries(monkeypatch):
    attempts = []

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"message": {"content": "ok"}}

    def fake_post(url, json, timeout):
        attempts.append(url)
        if len(attempts) == 1:
            raise llm_client.requests.exceptions.ConnectionError("offline")
        return Response()

    monkeypatch.setattr(llm_client.requests, "post", fake_post)
    monkeypatch.setattr(llm_client.time, "sleep", lambda _: None)

    assert llm_client.chat_with_llm([{"role": "user", "content": "test"}]) == "ok"
    assert len(attempts) == 2


def test_deterministic_unique_product_match(monkeypatch):
    calls = []

    def fake_execute(tool_name, arguments, customer_id, customer_message):
        calls.append(tool_name)
        if tool_name == "get_customer_orders":
            return {
                "success": True,
                "data": {
                    "orders": [
                        {"order_id": "ORD1001", "product": "Laptop"},
                        {"order_id": "ORD1005", "product": "Monitor"},
                    ]
                },
            }
        if tool_name == "get_order_details":
            return {
                "success": True,
                "data": {
                    "order_id": "ORD1001",
                    "product": "Laptop",
                    "status": "SHIPPED",
                    "delivery_date": "2026-12-23",
                },
            }
        raise AssertionError("Unexpected tool")

    monkeypatch.setattr("agent_nodes.execute_tool", fake_execute)

    result = deterministic_node({
        "classification": {"intent": "track_order"},
        "customer_id": "CUST1001",
        "message": "Where is it?",
        "context_message": "I ordered a laptop recently. Where is it?",
    })

    assert result["status"] == "ANSWERED"
    assert "ORD1001" in result["response"]
    assert "2026-12-23" in result["response"]
    assert calls == ["get_customer_orders", "get_order_details"]


def test_deterministic_explicit_order_uses_direct_tool(monkeypatch):
    calls = []

    def fake_execute(tool_name, arguments, customer_id, customer_message):
        calls.append((tool_name, arguments))
        return {
            "success": True,
            "data": {
                "order_id": "ORD1001",
                "product": "Laptop",
                "status": "SHIPPED",
                "delivery_date": "2026-12-23",
            },
        }

    monkeypatch.setattr("agent_nodes.execute_tool", fake_execute)

    result = deterministic_node({
        "classification": {"intent": "track_order"},
        "customer_id": "CUST1001",
        "message": "My order is ORD1001.",
        "context_message": "My order is ORD1001.",
    })

    assert result["status"] == "ANSWERED"
    assert calls == [(
        "get_order_details",
        {"order_id": "ORD1001"},
    )]


def test_deterministic_ambiguous_product_requests_clarification(monkeypatch):
    monkeypatch.setattr(
        "agent_nodes.execute_tool",
        lambda *args: {
            "success": True,
            "data": {
                "orders": [
                    {"order_id": "ORD1001", "product": "Laptop"},
                    {"order_id": "ORD1005", "product": "Laptop"},
                ]
            },
        },
    )

    result = deterministic_node({
        "classification": {"intent": "track_order"},
        "customer_id": "CUST1001",
        "message": "Where is my laptop?",
        "context_message": "Where is my laptop?",
    })

    assert result["status"] == "AWAITING_INFORMATION"
    assert "order id" in result["response"].lower()


def test_deterministic_one_authorized_order_needs_no_product_match(monkeypatch):
    calls = []

    def fake_execute(tool_name, arguments, customer_id, customer_message):
        calls.append(tool_name)
        if tool_name == "get_customer_orders":
            return {
                "success": True,
                "data": {
                    "orders": [
                        {"order_id": "ORD1003", "product": "Smartphone"},
                    ],
                },
            }
        if tool_name == "get_order_details":
            return {
                "success": True,
                "data": {
                    "order_id": "ORD1003",
                    "product": "Smartphone",
                    "status": "DELIVERED",
                    "delivery_date": "2026-12-14",
                },
            }
        raise AssertionError("Unexpected tool")

    monkeypatch.setattr("agent_nodes.execute_tool", fake_execute)

    result = deterministic_node({
        "classification": {"intent": "track_order"},
        "customer_id": "CUST1003",
        "message": "Can you check the status of my order?",
        "context_message": "Can you check the status of my order?",
    })

    assert result["status"] == "ANSWERED"
    assert "ORD1003" in result["response"]
    assert calls == ["get_customer_orders", "get_order_details"]


def test_deterministic_zero_authorized_orders_is_not_ambiguous(monkeypatch):
    monkeypatch.setattr(
        "agent_nodes.execute_tool",
        lambda *args: {
            "success": True,
            "data": {"orders": []},
        },
    )

    result = deterministic_node({
        "classification": {"intent": "track_order"},
        "customer_id": "CUST1003",
        "message": "Can you check the status of my order?",
        "context_message": "Can you check the status of my order?",
    })

    assert result["status"] == "ESCALATED"
    assert "could not find" in result["response"].lower()
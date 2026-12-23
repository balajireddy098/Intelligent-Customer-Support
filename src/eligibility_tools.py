from datetime import date

from support_tools import (
    get_order_details,
    get_payment_status,
    get_refund_status
)

from knowledge_tools import get_policy


def eligibility_result(eligible, reason, **details):

    return {
        "success": True,
        "eligible": eligible,
        "reason": reason,
        "requires_human_approval": eligible,
        **details
    }


def check_cancellation_eligibility(
    order_id,
    customer_id
):

    order_result = get_order_details(
        order_id, customer_id
    )

    if not order_result["success"]:
        return order_result

    policy_result = get_policy("cancellation")

    if not policy_result["success"]:
        return policy_result

    order = order_result["data"]
    policy = policy_result["data"]

    eligible_statuses = policy["eligible_statuses"]

    if order["status"] not in eligible_statuses:

        return eligibility_result(
            False,
            "Order cannot be directly cancelled "
            "in its current status.",
            order_id=order_id,
            order_status=order["status"]
        )

    return eligibility_result(
        True,
        "Order is eligible for a cancellation request.",
        order_id=order_id,
        order_status=order["status"]
    )


def check_refund_eligibility(
    order_id,
    customer_id,
    reference_date=None
):

    order_result = get_order_details(
        order_id, customer_id
    )

    if not order_result["success"]:
        return order_result

    policy_result = get_policy("refund")

    if not policy_result["success"]:
        return policy_result

    order = order_result["data"]
    policy = policy_result["data"]

    # Check whether a refund already exists
    refund_result = get_refund_status(
        order_id, customer_id
    )

    if refund_result["success"]:

        return eligibility_result(
            False,
            "A refund record already exists. "
            "Contact support for further review.",
            order_id=order_id,
            existing_refund=refund_result["data"]
        )

    # Check order status
    if order["status"] != "DELIVERED":

        return eligibility_result(
            False,
            "Standard product-return refund requires "
            "a delivered order.",
            order_id=order_id,
            order_status=order["status"]
        )

    # Verify payment
    payment_result = get_payment_status(
        order_id, customer_id
    )

    if not payment_result["success"]:
        return payment_result

    if payment_result["data"]["status"] != "SUCCESS":

        return eligibility_result(
            False,
            "Successful payment could not be verified.",
            order_id=order_id
        )

    # Verify delivery date
    if not order["delivery_date"]:

        return {
            "success": False,
            "error": "Delivery date unavailable"
        }

    try:

        delivery_date = date.fromisoformat(
            order["delivery_date"]
        )

        current_date = (
            date.fromisoformat(reference_date)
            if reference_date
            else date.today()
        )

    except (ValueError, TypeError):

        return {
            "success": False,
            "error": "Invalid date information"
        }

    days_since_delivery = (
        current_date - delivery_date
    ).days

    return_window = policy["return_window_days"]

    if days_since_delivery < 0:

        return {
            "success": False,
            "error": "Delivery date is in the future"
        }

    if days_since_delivery > return_window:

        return eligibility_result(
            False,
            "The return window has expired.",
            order_id=order_id,
            days_since_delivery=days_since_delivery,
            return_window_days=return_window
        )

    return eligibility_result(
        True,
        "Preliminary refund conditions satisfied. "
        "Product eligibility and human approval "
        "are still required.",
        order_id=order_id,
        days_since_delivery=days_since_delivery,
        return_window_days=return_window,
        processing_days=policy["processing_days"],
        requires_product_verification=True
    )
INTENT_CATEGORY = {
    # Account
    "create_account": "ACCOUNT",
    "delete_account": "ACCOUNT",
    "edit_account": "ACCOUNT",
    "recover_password": "ACCOUNT",
    "registration_problems": "ACCOUNT",
    "switch_account": "ACCOUNT",

    # Order
    "cancel_order": "ORDER",
    "change_order": "ORDER",
    "place_order": "ORDER",
    "track_order": "ORDER",

    # Refund
    "check_refund_policy": "REFUND",
    "get_refund": "REFUND",
    "track_refund": "REFUND",

    # Invoice
    "check_invoice": "INVOICE",
    "get_invoice": "INVOICE",

    # Contact
    "contact_customer_service": "CONTACT",
    "contact_human_agent": "CONTACT",

    # Payment
    "check_payment_methods": "PAYMENT",
    "payment_issue": "PAYMENT",

    # Feedback
    "complaint": "FEEDBACK",
    "review": "FEEDBACK",

    # Delivery
    "delivery_options": "DELIVERY",
    "delivery_period": "DELIVERY",

    # Shipping
    "change_shipping_address": "SHIPPING",
    "set_up_shipping_address": "SHIPPING",

    # Subscription
    "newsletter_subscription": "SUBSCRIPTION",

    # Cancellation
    "check_cancellation_fee": "CANCEL"
}

CATEGORY_DEPARTMENT = {
    "ACCOUNT": "Account Support",
    "ORDER": "Order Management",
    "CANCEL": "Order Management",
    "REFUND": "Finance and Billing",
    "INVOICE": "Finance and Billing",
    "PAYMENT": "Finance and Billing",
    "CONTACT": "Customer Support",
    "FEEDBACK": "Customer Relations",
    "DELIVERY": "Logistics",
    "SHIPPING": "Logistics",
    "SUBSCRIPTION": "Subscription Support",
    "UNKNOWN": "Customer Support"
}

APPROVAL_REQUIRED = {
    "cancel_order",
    "change_order",
    "place_order",
    "get_refund",
    "delete_account",
    "edit_account",
    "change_shipping_address",
    "set_up_shipping_address"
}

HIGH_PRIORITY_INTENTS = {
    "payment_issue",
    "complaint",
    "contact_human_agent"
}

LOW_PRIORITY_INTENTS = {
    "review",
    "newsletter_subscription",
    "delivery_options",
    "check_payment_methods"
}
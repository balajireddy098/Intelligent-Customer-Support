from contextlib import closing
from database import get_connection


def fetch_one(query, parameters):

    with closing(get_connection()) as conn:

        row = conn.execute(
            query,
            parameters
        ).fetchone()

        return dict(row) if row else None


def get_customer_details(customer_id):

    customer = fetch_one(
        """
        SELECT customer_id, name, account_status
        FROM customers
        WHERE customer_id = ?
        """,
        (customer_id,)
    )

    if not customer:
        return {
            "success": False,
            "error": "Customer not found"
        }

    return {
        "success": True,
        "data": customer
    }


def get_customer_orders(customer_id):
    with closing(get_connection()) as conn:
        rows = conn.execute(
            """
            SELECT order_id, product, amount, order_date,
                   delivery_date, status
            FROM orders
            WHERE customer_id = ?
            ORDER BY order_date DESC
            """,
            (customer_id,),
        ).fetchall()

    if not rows:
        return {
            "success": True,
            "data": {"orders": []}
        }

    return {
        "success": True,
        "data": {
            "orders": [dict(row) for row in rows]
        }
    }


def get_order_details(order_id, customer_id):

    order = fetch_one(
        """
        SELECT order_id, product, amount,
               order_date, delivery_date, status
        FROM orders
        WHERE order_id = ?
        AND customer_id = ?
        """,
        (order_id, customer_id)
    )

    if not order:
        return {
            "success": False,
            "error": "Order not found or access denied"
        }

    return {
        "success": True,
        "data": order
    }


def get_payment_status(order_id, customer_id):

    payment = fetch_one(
        """
        SELECT p.payment_id, p.order_id,
               p.amount, p.payment_method, p.status
        FROM payments p
        JOIN orders o
        ON p.order_id = o.order_id
        WHERE p.order_id = ?
        AND o.customer_id = ?
        ORDER BY p.payment_id DESC
        LIMIT 1
        """,
        (order_id, customer_id)
    )

    if not payment:
        return {
            "success": False,
            "error": "Payment not found or access denied"
        }

    return {
        "success": True,
        "data": payment
    }


def get_refund_status(order_id, customer_id):

    refund = fetch_one(
        """
        SELECT r.refund_id, r.order_id,
               r.amount, r.status, r.expected_date
        FROM refunds r
        JOIN orders o
        ON r.order_id = o.order_id
        WHERE r.order_id = ?
        AND o.customer_id = ?
        ORDER BY r.refund_id DESC
        LIMIT 1
        """,
        (order_id, customer_id)
    )

    if not refund:
        return {
            "success": False,
            "error": "Refund not found or access denied"
        }

    return {
        "success": True,
        "data": refund
    }
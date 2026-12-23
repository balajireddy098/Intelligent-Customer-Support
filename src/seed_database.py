from database import get_connection, initialize_database
from auth import hash_password


def seed_database():

    initialize_database()

    customers = [
        ("CUST1001", "Demo Customer 1",
         "customer1@example.com", "ACTIVE"),

        ("CUST1002", "Demo Customer 2",
         "customer2@example.com", "ACTIVE"),

        ("CUST1003", "Demo Customer 3",
         "customer3@example.com", "ACTIVE"),

        ("CUST1004", "Demo Customer 4",
         "customer4@example.com", "ACTIVE"),

        ("CUST1005", "Demo Customer 5",
         "customer5@example.com", "LOCKED")
    ]

    orders = [
        ("ORD1001", "CUST1001", "Laptop", 55000,
         "2026-12-15", "2026-12-23", "SHIPPED"),

        ("ORD1002", "CUST1002", "Headphones", 2500,
         "2026-12-19", "2026-12-25", "PROCESSING"),

        ("ORD1003", "CUST1003", "Smartphone", 25000,
         "2026-12-10", "2026-12-14", "DELIVERED"),

        ("ORD1004", "CUST1004", "Keyboard", 1500,
         "2026-12-12", None, "CANCELLED"),

        ("ORD1005", "CUST1001", "Monitor", 12000,
         "2026-12-18", "2026-12-26", "PAYMENT_PENDING")
    ]

    payments = [
        ("PAY1001", "ORD1001", 55000, "UPI", "SUCCESS"),
        ("PAY1002", "ORD1002", 2500, "CARD", "SUCCESS"),
        ("PAY1003", "ORD1003", 25000, "UPI", "SUCCESS"),
        ("PAY1004", "ORD1004", 1500, "CARD", "SUCCESS"),
        ("PAY1005", "ORD1005", 12000, "UPI", "FAILED")
    ]

    refunds = [
        ("REF1001", "ORD1004", 1500,
         "PROCESSING", "2026-12-24")
    ]

    with get_connection() as conn:

        conn.executemany("""
            INSERT OR IGNORE INTO customers
            VALUES (?, ?, ?, ?)
        """, customers)

        conn.executemany("""
            INSERT OR IGNORE INTO orders
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, orders)

        conn.executemany("""
            INSERT OR IGNORE INTO payments
            VALUES (?, ?, ?, ?, ?)
        """, payments)

        conn.executemany("""
            INSERT OR IGNORE INTO refunds
            VALUES (?, ?, ?, ?, ?)
        """, refunds)

        auth_accounts = [
            ("customer1@example.com", "Customer1!", "CUSTOMER", "Demo Customer 1", "CUST1001", None),
            ("customer2@example.com", "Customer2!", "CUSTOMER", "Demo Customer 2", "CUST1002", None),
            ("customer3@example.com", "Customer3!", "CUSTOMER", "Demo Customer 3", "CUST1003", None),
            ("customer4@example.com", "Customer4!", "CUSTOMER", "Demo Customer 4", "CUST1004", None),
            ("customer5@example.com", "Customer5!", "CUSTOMER", "Demo Customer 5", "CUST1005", None),
            ("orders.agent@example.com", "Support1!", "SUPPORT_AGENT", "Order Support Agent", None, "Order Management"),
            ("finance.agent@example.com", "Support2!", "SUPPORT_AGENT", "Finance Support Agent", None, "Finance and Billing"),
            ("account.agent@example.com", "Support3!", "SUPPORT_AGENT", "Account Support Agent", None, "Account Support"),
            ("customer.support@example.com", "Support4!", "SUPPORT_AGENT", "Customer Support Agent", None, "Customer Support"),
            ("relations.agent@example.com", "Support5!", "SUPPORT_AGENT", "Customer Relations Agent", None, "Customer Relations"),
            ("logistics.agent@example.com", "Support6!", "SUPPORT_AGENT", "Logistics Support Agent", None, "Logistics"),
            ("subscription.agent@example.com", "Support7!", "SUPPORT_AGENT", "Subscription Support Agent", None, "Subscription Support"),
            ("manager@example.com", "Manager1!", "MANAGER", "Demo Support Manager", None, None),
        ]

        for email, password, role, name, customer_id, department in auth_accounts:
            existing = conn.execute(
                "SELECT 1 FROM users WHERE email = ?",
                (email,),
            ).fetchone()
            if existing:
                conn.execute(
                    """
                    UPDATE users
                    SET role = ?, display_name = ?,
                        customer_id = ?, department = ?, is_active = 1
                    WHERE email = ?
                    """,
                    (role, name, customer_id, department, email),
                )
                continue

            salt, password_hash = hash_password(password)
            conn.execute(
                """
                INSERT INTO users (
                    email, password_salt, password_hash, role,
                    display_name, customer_id, department, is_active
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    email,
                    salt,
                    password_hash,
                    role,
                    name,
                    customer_id,
                    department,
                ),
            )

        tables = [
            "customers",
            "orders",
            "payments",
            "refunds",
            "tickets",
            "action_requests",
            "audit_logs"
        ]

        print("\nDatabase record counts:")

        for table in tables:
            count = conn.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            print(f"{table}: {count}")

    print("\nDatabase seeding completed.")


if __name__ == "__main__":
    seed_database()
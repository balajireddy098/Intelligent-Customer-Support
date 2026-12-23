import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "support.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _table_columns(connection, table_name):
    return {
        row["name"]
        for row in connection.execute(
            f"PRAGMA table_info({table_name})"
        ).fetchall()
    }


def migrate_database(connection):
    ticket_columns = _table_columns(connection, "tickets")
    for column, definition in {
        "processing_started_at": "TEXT",
        "processing_error": "TEXT",
        "processing_owner": "TEXT",
        "ai_recommendation": "TEXT",
        "internal_tool_results": "TEXT",
        "manual_decision": "INTEGER NOT NULL DEFAULT 0",
        "email_subject": "TEXT",
    }.items():
        if column not in ticket_columns:
            connection.execute(
                f"ALTER TABLE tickets ADD COLUMN {column} {definition}"
            )

    action_columns = _table_columns(connection, "action_requests")
    if "operation_key" not in action_columns:
        connection.execute(
            "ALTER TABLE action_requests ADD COLUMN operation_key TEXT"
        )

    connection.executescript("""
    CREATE TABLE IF NOT EXISTS ticket_messages (
        message_id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticket_id INTEGER NOT NULL,
        sender_role TEXT NOT NULL,
        visibility TEXT NOT NULL DEFAULT 'CUSTOMER_VISIBLE',
        message TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (ticket_id) REFERENCES tickets(ticket_id)
    );

    CREATE UNIQUE INDEX IF NOT EXISTS
    uq_active_action_operation
    ON action_requests(operation_key)
    WHERE operation_key IS NOT NULL
      AND status = 'PENDING_APPROVAL';
    """)

    existing_tickets = connection.execute(
        """
        SELECT ticket_id, message, response
        FROM tickets
        """
    ).fetchall()
    for ticket in existing_tickets:
        has_messages = connection.execute(
            "SELECT 1 FROM ticket_messages WHERE ticket_id = ?",
            (ticket["ticket_id"],),
        ).fetchone()
        if has_messages:
            continue
        connection.execute(
            """
            INSERT INTO ticket_messages (
                ticket_id, sender_role, visibility, message
            )
            VALUES (?, 'CUSTOMER', 'CUSTOMER_VISIBLE', ?)
            """,
            (ticket["ticket_id"], ticket["message"]),
        )
        if ticket["response"]:
            connection.execute(
                """
                INSERT INTO ticket_messages (
                    ticket_id, sender_role, visibility, message
                )
                VALUES (?, 'AI', 'CUSTOMER_VISIBLE', ?)
                """,
                (ticket["ticket_id"], ticket["response"]),
            )


def initialize_database():

    with get_connection() as conn:

        conn.executescript("""
        CREATE TABLE IF NOT EXISTS customers (
            customer_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            account_status TEXT DEFAULT 'ACTIVE'
        );

        CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL,
            product TEXT NOT NULL,
            amount REAL NOT NULL,
            order_date TEXT,
            delivery_date TEXT,
            status TEXT NOT NULL,
            FOREIGN KEY (customer_id)
                REFERENCES customers(customer_id)
        );

        CREATE TABLE IF NOT EXISTS payments (
            payment_id TEXT PRIMARY KEY,
            order_id TEXT NOT NULL,
            amount REAL NOT NULL,
            payment_method TEXT,
            status TEXT NOT NULL,
            FOREIGN KEY (order_id)
                REFERENCES orders(order_id)
        );

        CREATE TABLE IF NOT EXISTS refunds (
            refund_id TEXT PRIMARY KEY,
            order_id TEXT NOT NULL,
            amount REAL NOT NULL,
            status TEXT NOT NULL,
            expected_date TEXT,
            FOREIGN KEY (order_id)
                REFERENCES orders(order_id)
        );

        CREATE TABLE IF NOT EXISTS tickets (
            ticket_id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id TEXT,
            message TEXT NOT NULL,
            channel TEXT DEFAULT 'Web',
            email_subject TEXT,
            category TEXT,
            intent TEXT,
            priority TEXT,
            department TEXT,
            sentiment TEXT,
            response TEXT,
            status TEXT DEFAULT 'OPEN',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (customer_id)
                REFERENCES customers(customer_id)
        );

        CREATE TABLE IF NOT EXISTS action_requests (
            request_id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL,
            action_type TEXT NOT NULL,
            details TEXT,
            status TEXT DEFAULT 'PENDING_APPROVAL',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (ticket_id)
                REFERENCES tickets(ticket_id)
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL,
            action TEXT NOT NULL,
            details TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (ticket_id)
                REFERENCES tickets(ticket_id)
        );

        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password_salt TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            display_name TEXT NOT NULL,
            customer_id TEXT,
            department TEXT,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (customer_id)
                REFERENCES customers(customer_id)
        );

        CREATE TABLE IF NOT EXISTS auth_tokens (
            token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            expires_at TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id)
                REFERENCES users(user_id)
                ON DELETE CASCADE
        );
        """)

        # Repair partially created schema versions without rewriting existing data.
        if "users" in {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }:
            user_columns = _table_columns(conn, "users")
            missing_user_columns = {
                "department": "TEXT",
                "customer_id": "TEXT",
                "is_active": "INTEGER NOT NULL DEFAULT 1"
            }
            for column, definition in missing_user_columns.items():
                if column not in user_columns:
                    conn.execute(
                        f"ALTER TABLE users ADD COLUMN {column} {definition}"
                    )

        migrate_database(conn)

    print("Database initialized successfully.")
    print("Database location:", DB_PATH)


if __name__ == "__main__":
    initialize_database()
    
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Depends, Header, HTTPException, status

from database import get_connection


PASSWORD_ITERATIONS = 200_000
TOKEN_LIFETIME_HOURS = 12


def hash_password(password):
    if not isinstance(password, str) or len(password) < 8 or len(password) > 128:
        raise ValueError("Password must be between 8 and 128 characters")

    salt = secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("ascii"),
        PASSWORD_ITERATIONS,
    )
    return salt, derived.hex()


def verify_password(password, salt, expected_hash):
    if not isinstance(password, str):
        return False

    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("ascii"),
        PASSWORD_ITERATIONS,
    )
    return hmac.compare_digest(derived.hex(), expected_hash)


def hash_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(user_id):
    token = secrets.token_urlsafe(32)
    expires_at = (
        datetime.now(timezone.utc)
        + timedelta(hours=TOKEN_LIFETIME_HOURS)
    ).isoformat()

    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO auth_tokens (
                token_hash, user_id, expires_at
            )
            VALUES (?, ?, ?)
            """,
            (hash_token(token), user_id, expires_at),
        )

    return token


def get_user_by_email(email):
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT user_id, email, password_salt, password_hash,
                   role, display_name, customer_id, department, is_active
            FROM users
            WHERE email = ?
            """,
            (email.strip().lower(),),
        ).fetchone()
        return dict(row) if row else None


def authenticate_user(email, password):
    user = get_user_by_email(email)
    if not user or not user["is_active"]:
        raise ValueError("Invalid email or password")

    if not verify_password(
        password,
        user["password_salt"],
        user["password_hash"],
    ):
        raise ValueError("Invalid email or password")

    return user


def register_customer(email, password, display_name):
    email = email.strip().lower()
    display_name = display_name.strip()

    if not display_name:
        raise ValueError("Display name is required")

    with get_connection() as connection:
        if connection.execute(
            "SELECT 1 FROM users WHERE email = ?",
            (email,),
        ).fetchone():
            raise ValueError("Email is already registered")

        salt, password_hash = hash_password(password)

        while True:
            customer_id = f"CUST{secrets.randbelow(900000) + 100000}"
            if not connection.execute(
                "SELECT 1 FROM customers WHERE customer_id = ?",
                (customer_id,),
            ).fetchone():
                break

        cursor = connection.execute(
            """
            INSERT INTO customers (
                customer_id, name, email, account_status
            )
            VALUES (?, ?, ?, 'ACTIVE')
            """,
            (customer_id, display_name, email),
        )
        connection.execute(
            """
            INSERT INTO users (
                email, password_salt, password_hash, role,
                display_name, customer_id, department, is_active
            )
            VALUES (?, ?, ?, 'CUSTOMER', ?, ?, NULL, 1)
            """,
            (
                email,
                salt,
                password_hash,
                display_name,
                customer_id,
            ),
        )

    user = get_user_by_email(email)
    return user


def revoke_token(token):
    if not token:
        return
    with get_connection() as connection:
        connection.execute(
            "DELETE FROM auth_tokens WHERE token_hash = ?",
            (hash_token(token),),
        )


def get_current_user(authorization: str = Header(None)):
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT u.user_id, u.email, u.role, u.display_name,
                   u.customer_id, u.department, u.is_active,
                   t.expires_at
            FROM auth_tokens t
            JOIN users u ON u.user_id = t.user_id
            WHERE t.token_hash = ?
            """,
            (hash_token(token),),
        ).fetchone()

    if not row or not row["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or inactive authentication",
        )

    expires_at = datetime.fromisoformat(row["expires_at"])
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at <= datetime.now(timezone.utc):
        revoke_token(token)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication expired",
        )

    return dict(row)

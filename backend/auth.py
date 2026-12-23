"""Environment-configured credentials and revocable browser sessions."""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from dataclasses import dataclass
from getpass import getpass
from pathlib import Path
from typing import Iterator

from backend.config import PROJECT_ROOT

SESSION_COOKIE_NAME = "gpi_session"
SESSION_TTL_SECONDS = 8 * 60 * 60
PASSWORD_HASH_ITERATIONS = 600_000
MAX_LOGIN_ATTEMPTS = 10
LOGIN_ATTEMPT_WINDOW_SECONDS = 15 * 60
_MAX_PASSWORD_HASH_ITERATIONS = 5_000_000


class AuthConfigurationError(ValueError):
    """Raised when required authentication settings are missing or invalid."""


@dataclass(frozen=True)
class AuthSettings:
    email: str
    password_hash: str
    secret_key: str
    cookie_secure: bool
    session_db: Path

    @property
    def fingerprint(self) -> str:
        value = f"{self.email.casefold()}:{self.password_hash}:{self.secret_key}"
        return hashlib.sha256(value.encode("utf-8")).hexdigest()


def get_auth_settings() -> AuthSettings:
    email = os.getenv("AUTH_EMAIL", "").strip()
    password_hash = os.getenv("AUTH_PASSWORD_HASH", "").strip()
    secret_key = os.getenv("AUTH_SECRET_KEY", "")
    if not email or not password_hash or len(secret_key.encode("utf-8")) < 32:
        raise AuthConfigurationError(
            "Authentication is not configured on the server."
        )

    secure_value = os.getenv("AUTH_COOKIE_SECURE", "true").strip().casefold()
    if secure_value not in {"true", "false"}:
        raise AuthConfigurationError("AUTH_COOKIE_SECURE must be true or false.")

    settings = AuthSettings(
        email=email,
        password_hash=password_hash,
        secret_key=secret_key,
        cookie_secure=secure_value == "true",
        session_db=Path(
            os.getenv(
                "AUTH_SESSION_DB",
                str(PROJECT_ROOT / "data" / "auth_sessions.sqlite3"),
            )
        ),
    )
    _decode_password_hash(settings.password_hash)
    return settings


def _decode_password_hash(encoded: str) -> tuple[int, bytes, bytes]:
    try:
        algorithm, raw_iterations, salt, raw_digest = encoded.split("$", 3)
        iterations = int(raw_iterations)
        if (
            algorithm != "pbkdf2_sha256"
            or iterations < PASSWORD_HASH_ITERATIONS
            or iterations > _MAX_PASSWORD_HASH_ITERATIONS
            or not salt
        ):
            raise ValueError
        expected = base64.urlsafe_b64decode(raw_digest + "=" * (-len(raw_digest) % 4))
        if len(expected) != hashlib.sha256().digest_size:
            raise ValueError
        return iterations, salt.encode("utf-8"), expected
    except (ValueError, TypeError) as exc:
        raise AuthConfigurationError(
            "AUTH_PASSWORD_HASH must be a valid PBKDF2-SHA256 password hash."
        ) from exc


def verify_password(password: str, encoded_hash: str) -> bool:
    iterations, salt, expected = _decode_password_hash(encoded_hash)
    actual = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iterations
    )
    return hmac.compare_digest(actual, expected)


def _hash_session_id(session_id: str, settings: AuthSettings) -> str:
    return hmac.new(
        settings.secret_key.encode("utf-8"),
        session_id.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


@contextmanager
def _connect(settings: AuthSettings) -> Iterator[sqlite3.Connection]:
    settings.session_db.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(settings.session_db, timeout=5)
    try:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS auth_sessions (
                session_hash TEXT PRIMARY KEY,
                expires_at INTEGER NOT NULL,
                auth_fingerprint TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS auth_login_attempts (
                client_hash TEXT NOT NULL,
                attempted_at INTEGER NOT NULL
            )
            """
        )
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def create_session(settings: AuthSettings) -> tuple[str, int]:
    session_id = secrets.token_urlsafe(32)
    expires_at = int(time.time()) + SESSION_TTL_SECONDS
    with _connect(settings) as connection:
        connection.execute(
            "DELETE FROM auth_sessions WHERE expires_at <= ?", (int(time.time()),)
        )
        connection.execute(
            """
            INSERT INTO auth_sessions (session_hash, expires_at, auth_fingerprint)
            VALUES (?, ?, ?)
            """,
            (_hash_session_id(session_id, settings), expires_at, settings.fingerprint),
        )
    return session_id, expires_at


def is_session_valid(session_id: str | None, settings: AuthSettings) -> bool:
    if not session_id or len(session_id) > 128:
        return False
    with _connect(settings) as connection:
        row = connection.execute(
            """
            SELECT 1 FROM auth_sessions
            WHERE session_hash = ? AND expires_at > ? AND auth_fingerprint = ?
            """,
            (
                _hash_session_id(session_id, settings),
                int(time.time()),
                settings.fingerprint,
            ),
        ).fetchone()
    return row is not None


def revoke_session(session_id: str | None, settings: AuthSettings) -> None:
    if not session_id or len(session_id) > 128:
        return
    with _connect(settings) as connection:
        connection.execute(
            "DELETE FROM auth_sessions WHERE session_hash = ?",
            (_hash_session_id(session_id, settings),),
        )


def _hash_client_ip(client_ip: str, settings: AuthSettings) -> str:
    return hmac.new(
        settings.secret_key.encode("utf-8"),
        client_ip.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def start_login_attempt(settings: AuthSettings, client_ip: str) -> bool:
    now = int(time.time())
    cutoff = now - LOGIN_ATTEMPT_WINDOW_SECONDS
    client_hash = _hash_client_ip(client_ip, settings)
    with _connect(settings) as connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            "DELETE FROM auth_login_attempts WHERE attempted_at <= ?", (cutoff,)
        )
        count = connection.execute(
            """
            SELECT COUNT(*) FROM auth_login_attempts
            WHERE client_hash = ? AND attempted_at > ?
            """,
            (client_hash, cutoff),
        ).fetchone()[0]
        if count >= MAX_LOGIN_ATTEMPTS:
            return False
        connection.execute(
            "INSERT INTO auth_login_attempts (client_hash, attempted_at) VALUES (?, ?)",
            (client_hash, now),
        )
    return True


def clear_login_attempts(settings: AuthSettings, client_ip: str) -> None:
    with _connect(settings) as connection:
        connection.execute(
            "DELETE FROM auth_login_attempts WHERE client_hash = ?",
            (_hash_client_ip(client_ip, settings),),
        )


def _generate_password_hash(password: str) -> str:
    salt = secrets.token_urlsafe(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PASSWORD_HASH_ITERATIONS,
    )
    encoded_digest = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return f"pbkdf2_sha256${PASSWORD_HASH_ITERATIONS}${salt}${encoded_digest}"


if __name__ == "__main__":
    print(_generate_password_hash(getpass("Login password: ")))

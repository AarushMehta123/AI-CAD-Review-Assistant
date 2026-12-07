"""Accounts and sessions.

Passwords are hashed with scrypt from the standard library, so no new
dependency is needed. A session is a random token held by the browser in an
HttpOnly cookie; the store keeps only its SHA-256, so a leaked store cannot be
replayed as a login.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone

from app.core.config import Settings
from app.core.errors import (
    AuthenticationError,
    ConflictError,
    TooManyRequestsError,
    ValidationError,
)
from app.models.domain import Session, User
from app.repositories.base import Repository

_SCRYPT_N, _SCRYPT_R, _SCRYPT_P = 2**14, 8, 1
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_MIN_PASSWORD = 8
_LOGIN_WINDOW_SECONDS = 15 * 60


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode(), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=32
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt_hex, digest_hex = stored.split("$")
        if scheme != "scrypt":
            return False
        digest = hashlib.scrypt(
            password.encode(),
            salt=bytes.fromhex(salt_hex),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(digest_hex) // 2,
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest.hex(), digest_hex)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# Verified against when the email is unknown, so a wrong email takes as long
# as a wrong password and response time does not reveal which accounts exist.
_DUMMY_HASH = hash_password("not-a-real-password")


class _LoginThrottle:
    """Failed sign-ins per email in a sliding window. In-memory, per process."""

    def __init__(self) -> None:
        self._failures: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str, limit: int) -> None:
        now = time.time()
        with self._lock:
            recent = [t for t in self._failures.get(key, []) if t > now - _LOGIN_WINDOW_SECONDS]
            self._failures[key] = recent
            if len(recent) >= limit:
                raise TooManyRequestsError(
                    "Too many failed sign-in attempts. Try again in 15 minutes."
                )

    def fail(self, key: str) -> None:
        with self._lock:
            self._failures.setdefault(key, []).append(time.time())

    def clear(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)


_throttle = _LoginThrottle()


def normalize_email(email: str) -> str:
    return email.strip().lower()


class AuthService:
    def __init__(self, repo: Repository, settings: Settings) -> None:
        self.repo = repo
        self.settings = settings

    # --- accounts ----------------------------------------------------------
    def sign_up(self, name: str, email: str, password: str) -> User:
        name = name.strip()
        email = normalize_email(email)
        if not name or len(name) > 80:
            raise ValidationError("Enter your name (up to 80 characters).")
        if not _EMAIL.match(email) or len(email) > 254:
            raise ValidationError("Enter a valid email address.")
        if len(password) < _MIN_PASSWORD:
            raise ValidationError(f"Use a password of at least {_MIN_PASSWORD} characters.")
        if len(password) > 256:
            raise ValidationError("That password is too long.")
        if self.repo.get_user_by_email(email) is not None:
            raise ConflictError("An account with that email already exists. Sign in instead.")

        first_account = self.repo.count_users() == 0
        user = self.repo.add_user(
            User(email=email, name=name, password_hash=hash_password(password))
        )
        if first_account:
            # Work saved before accounts existed belongs to whoever ran the
            # app then, which on a local install is the first person to sign up.
            self.repo.adopt_unowned(user.id)
        return user

    def authenticate(self, email: str, password: str) -> User:
        email = normalize_email(email)
        _throttle.check(email, self.settings.login_attempts_per_window)
        user = self.repo.get_user_by_email(email)
        if user is None:
            verify_password(password, _DUMMY_HASH)
            _throttle.fail(email)
            raise AuthenticationError("That email and password do not match an account.")
        if not verify_password(password, user.password_hash):
            _throttle.fail(email)
            raise AuthenticationError("That email and password do not match an account.")
        _throttle.clear(email)
        return user

    # --- sessions ----------------------------------------------------------
    def start_session(self, user: User) -> str:
        """Create a session and return its token (shown to the browser only)."""
        token = secrets.token_urlsafe(32)
        now = datetime.now(timezone.utc)
        self.repo.add_session(
            Session(
                token_hash=hash_token(token),
                user_id=user.id,
                created_at=now,
                expires_at=now + timedelta(days=self.settings.session_days),
            )
        )
        return token

    def user_for_token(self, token: str | None) -> User | None:
        if not token:
            return None
        session = self.repo.get_session(hash_token(token))
        if session is None:
            return None
        if session.expires_at <= datetime.now(timezone.utc):
            self.repo.delete_session(session.token_hash)
            return None
        return self.repo.get_user(session.user_id)

    def end_session(self, token: str | None) -> None:
        if token:
            self.repo.delete_session(hash_token(token))

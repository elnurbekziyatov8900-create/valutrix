"""Human-friendly, unguessable public identifiers."""

from __future__ import annotations

import hashlib
import secrets

# Crockford-like alphabet without ambiguous characters (0/O, 1/I/L).
_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"


def random_code(length: int) -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(length))


def new_order_public_id() -> str:
    return f"PRM-{random_code(7)}"


def new_payment_public_id() -> str:
    return f"PAY{random_code(12)}"


def new_api_key() -> str:
    return "pk_" + secrets.token_urlsafe(32)


def hash_api_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()

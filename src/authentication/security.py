"""Temporary demo-only hashing for the Pyodide/Flet Studio prototype.

SHA-256 is not suitable for production password storage. Replace this module
with Argon2 when the desktop deployment phase begins.
"""

import hashlib
import hmac


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def verify_password(password: str, stored_hash: str) -> bool:
    candidate = hash_password(password)
    return hmac.compare_digest(candidate, stored_hash)

"""Signing of requests between the candidate portal and HR (used by BOTH sides).

This file uses only the Python standard library, so the exact same file can be copied to the HR system
and to the simulator. Both sides must use the same secret (HR_SHARED_SECRET).

How it works, in plain words
- The sender adds 3 headers: a timestamp, a random one-time nonce, and a signature.
- The signature is a fingerprint (HMAC-SHA256) made from the secret plus: the timestamp, the nonce, the HTTP method,
  the path with query string, and a fingerprint of the body. Change anything and the signature no longer matches.
- The receiver recomputes it, compares in constant time, rejects requests older/newer than 5 minutes, and remembers
  every nonce for that time, so a copied request cannot be replayed.
The secret itself is never sent.
"""
import hashlib
import hmac
import re
import secrets
import threading
import time
from typing import Dict, Mapping, Optional

HEADER_TIMESTAMP = "X-HS-Timestamp"
HEADER_NONCE = "X-HS-Nonce"
HEADER_SIGNATURE = "X-HS-Signature"
WINDOW_SECONDS = 300  # requests older or newer than 5 minutes are rejected

_NONCE_RE = re.compile(r"^[A-Za-z0-9_\-]{16,128}$")
_TIMESTAMP_RE = re.compile(r"^[0-9]{1,12}$")


class SignatureError(Exception):
    """The request is not properly signed. `reason` is a short code for logs, never shown with the secret."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def body_hash(body: bytes) -> str:
    return hashlib.sha256(body or b"").hexdigest()


def compute_signature(secret: str, timestamp: str, nonce: str, method: str, path_with_query: str, body: bytes) -> str:
    message = f"{timestamp}.{nonce}.{method.upper()}.{path_with_query}.{body_hash(body)}"
    return hmac.new(secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()


def sign_request(
    secret: str,
    method: str,
    path_with_query: str,
    body: bytes = b"",
    now: Optional[float] = None,
    nonce: Optional[str] = None,
) -> Dict[str, str]:
    """Returns the 3 headers to add to a request."""
    timestamp = str(int(now if now is not None else time.time()))
    nonce = nonce or secrets.token_urlsafe(24)
    return {
        HEADER_TIMESTAMP: timestamp,
        HEADER_NONCE: nonce,
        HEADER_SIGNATURE: compute_signature(secret, timestamp, nonce, method, path_with_query, body),
    }


class NonceCache:
    """Remembers nonces that were already used, long enough that an old request can never be replayed."""

    def __init__(self, ttl_seconds: int = WINDOW_SECONDS * 2, max_entries: int = 50_000):
        self._ttl = ttl_seconds
        self._max = max_entries
        self._seen: Dict[str, float] = {}
        self._lock = threading.Lock()

    def use(self, nonce: str, now: float) -> bool:
        """True if the nonce is new (and is now remembered); False if it was used before."""
        with self._lock:
            if len(self._seen) >= self._max // 2:  # tidy up now and then
                self._seen = {n: expires for n, expires in self._seen.items() if expires > now}
            if nonce in self._seen and self._seen[nonce] > now:
                return False
            if len(self._seen) >= self._max:
                raise SignatureError("busy")  # fail closed: never accept something we cannot remember
            self._seen[nonce] = now + self._ttl
            return True


def verify_request(
    secret: str,
    headers: Mapping[str, str],
    method: str,
    path_with_query: str,
    body: bytes,
    nonces: NonceCache,
    now: Optional[float] = None,
    window: int = WINDOW_SECONDS,
) -> None:
    """Returns None if the request is genuine, otherwise raises SignatureError(reason)."""
    if not secret:
        raise SignatureError("not_configured")  # an empty secret would make signatures guessable
    lowered = {str(k).lower(): v for k, v in headers.items()}
    timestamp = (lowered.get(HEADER_TIMESTAMP.lower()) or "").strip()
    nonce = (lowered.get(HEADER_NONCE.lower()) or "").strip()
    signature = (lowered.get(HEADER_SIGNATURE.lower()) or "").strip().lower()
    if not timestamp or not nonce or not signature:
        raise SignatureError("missing_headers")
    if not _TIMESTAMP_RE.match(timestamp) or not _NONCE_RE.match(nonce):
        raise SignatureError("bad_format")

    current = now if now is not None else time.time()
    if abs(current - int(timestamp)) > window:
        raise SignatureError("expired")

    expected = compute_signature(secret, timestamp, nonce, method, path_with_query, body)
    if not hmac.compare_digest(expected.encode("ascii"), signature.encode("utf-8", "ignore")):
        raise SignatureError("bad_signature")

    # Only a correctly signed request may use up a nonce, so strangers cannot fill the memory with junk.
    if not nonces.use(nonce, current):
        raise SignatureError("replay")

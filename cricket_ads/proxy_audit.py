from __future__ import annotations

import hashlib
import hmac
import ipaddress
import sqlite3
import time
from pathlib import Path

DEFAULT_RETENTION_DAYS = 5


class ProxyAuditStore:
    """Stores consented, keyed IP fingerprints for an external trusted proxy."""

    def __init__(
        self,
        database_path: str | Path,
        hmac_key: bytes,
        retention_days: int = DEFAULT_RETENTION_DAYS,
    ) -> None:
        if len(hmac_key) < 32:
            raise ValueError("The audit HMAC key must contain at least 32 bytes.")
        if retention_days < 1:
            raise ValueError("retention_days must be at least one.")
        self._key = hmac_key
        self._retention_seconds = retention_days * 24 * 60 * 60
        self._connection = sqlite3.connect(str(database_path))
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS consented_ip_audit (
                ip_fingerprint TEXT NOT NULL,
                recorded_at INTEGER NOT NULL,
                expires_at INTEGER NOT NULL
            )
            """
        )
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS audit_expiry_idx ON consented_ip_audit(expires_at)"
        )
        self._connection.commit()

    def record(
        self,
        client_ip: str,
        consented: bool,
        now: int | None = None,
    ) -> str | None:
        if not consented:
            return None
        try:
            normalized_ip = ipaddress.ip_address(client_ip).compressed
        except ValueError as error:
            raise ValueError("client_ip must be a valid IP address from the trusted proxy.") from error

        current_time = int(time.time()) if now is None else int(now)
        fingerprint = hmac.new(
            self._key, normalized_ip.encode("ascii"), hashlib.sha256
        ).hexdigest()
        self._connection.execute(
            "DELETE FROM consented_ip_audit WHERE expires_at <= ?", (current_time,)
        )
        self._connection.execute(
            "INSERT INTO consented_ip_audit (ip_fingerprint, recorded_at, expires_at) "
            "VALUES (?, ?, ?)",
            (fingerprint, current_time, current_time + self._retention_seconds),
        )
        self._connection.commit()
        return fingerprint

    def purge_expired(self, now: int | None = None) -> int:
        current_time = int(time.time()) if now is None else int(now)
        cursor = self._connection.execute(
            "DELETE FROM consented_ip_audit WHERE expires_at <= ?", (current_time,)
        )
        self._connection.commit()
        return cursor.rowcount

    def count(self) -> int:
        row = self._connection.execute(
            "SELECT COUNT(*) FROM consented_ip_audit"
        ).fetchone()
        return int(row[0])

    def close(self) -> None:
        self._connection.close()

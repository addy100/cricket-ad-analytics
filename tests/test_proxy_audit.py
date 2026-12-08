import tempfile
import unittest
from pathlib import Path

from cricket_ads.proxy_audit import ProxyAuditStore


class ProxyAuditTests(unittest.TestCase):
    def test_records_only_consented_keyed_ip_and_expires_after_five_days(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ProxyAuditStore(
                Path(directory) / "audit.db",
                b"test-key-that-is-at-least-thirty-two-bytes",
            )
            self.assertIsNone(store.record("192.0.2.10", False, now=100))
            self.assertEqual(store.count(), 0)

            fingerprint = store.record("192.0.2.10", True, now=100)
            self.assertNotEqual(fingerprint, "192.0.2.10")
            self.assertEqual(store.count(), 1)
            self.assertEqual(store.purge_expired(now=100 + 5 * 24 * 60 * 60), 1)
            self.assertEqual(store.count(), 0)
            store.close()

    def test_rejects_short_keys_and_invalid_addresses(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "32 bytes"):
                ProxyAuditStore(Path(directory) / "bad.db", b"short")

            store = ProxyAuditStore(
                Path(directory) / "audit.db",
                b"test-key-that-is-at-least-thirty-two-bytes",
            )
            with self.assertRaisesRegex(ValueError, "valid IP address"):
                store.record("not-an-ip", True, now=0)
            store.close()


if __name__ == "__main__":
    unittest.main()

"""Request signing between the candidate portal and HR. Plain unittest style: runs with pytest or `python -m unittest`."""
import unittest

from app.hr_signing import (
    HEADER_NONCE, HEADER_SIGNATURE, HEADER_TIMESTAMP, NonceCache, SignatureError, compute_signature, sign_request,
    verify_request,
)

SECRET = "s3cret-shared-with-hr"
NOW = 1_800_000_000.0


def check(headers, method="POST", path="/integration/applications", body=b"hello", nonces=None, now=NOW, secret=SECRET):
    verify_request(secret, headers, method, path, body, nonces or NonceCache(), now=now)


def reason_of(**kwargs):
    try:
        check(**kwargs)
    except SignatureError as exc:
        return exc.reason
    return None


class SigningTests(unittest.TestCase):
    def signed(self, method="POST", path="/integration/applications", body=b"hello", now=NOW, nonce=None):
        return sign_request(SECRET, method, path, body, now=now, nonce=nonce)

    def test_known_answers_so_the_hr_side_can_match(self):
        # If these change, the HR side (which must use the same scheme) would stop accepting our requests.
        got = compute_signature("s3cret", "1700000000", "abcdefghijklmnop", "GET",
                                "/integration/status-changes?since=2026-11-30T10%3A00%3A00Z", b"")
        self.assertEqual(got, "089205eb422dc06fbd89f97db192ad5ec585db58bc7f05e11cb9bc0a22194247")
        got = compute_signature("s3cret", "1700000000", "abcdefghijklmnop", "post", "/integration/applications", b'{"a":1}')
        self.assertEqual(got, "1d308565434d01b96f66e9035a72b44202b1ee621e76facd347c9c98b5118e1e")  # method is upper-cased

    def test_good_request_is_accepted(self):
        self.assertIsNone(reason_of(headers=self.signed()))

    def test_headers_are_case_insensitive(self):
        headers = {k.lower(): v for k, v in self.signed().items()}
        self.assertIsNone(reason_of(headers=headers))

    def test_changed_body_path_method_or_secret_is_rejected(self):
        headers = self.signed()
        self.assertEqual(reason_of(headers=headers, body=b"hello!"), "bad_signature")
        self.assertEqual(reason_of(headers=headers, path="/integration/jobs"), "bad_signature")
        self.assertEqual(reason_of(headers=headers, method="GET"), "bad_signature")
        self.assertEqual(reason_of(headers=headers, secret="another-secret"), "bad_signature")

    def test_query_string_is_part_of_the_signature(self):
        headers = self.signed("GET", "/integration/status-changes?since=2026-01-01", b"")
        self.assertIsNone(reason_of(headers=headers, method="GET", path="/integration/status-changes?since=2026-01-01", body=b""))
        self.assertEqual(reason_of(headers=headers, method="GET", path="/integration/status-changes?since=1970-01-01", body=b""), "bad_signature")

    def test_tampered_signature_is_rejected(self):
        headers = self.signed()
        headers[HEADER_SIGNATURE] = "0" * 64
        self.assertEqual(reason_of(headers=headers), "bad_signature")
        headers[HEADER_SIGNATURE] = "not hex at all \u00e9"
        self.assertEqual(reason_of(headers=headers), "bad_signature")

    def test_old_and_future_timestamps_are_rejected(self):
        self.assertEqual(reason_of(headers=self.signed(now=NOW - 301)), "expired")
        self.assertEqual(reason_of(headers=self.signed(now=NOW + 301)), "expired")
        self.assertIsNone(reason_of(headers=self.signed(now=NOW - 299)))
        self.assertIsNone(reason_of(headers=self.signed(now=NOW + 299)))

    def test_missing_or_malformed_headers_are_rejected(self):
        for name in (HEADER_TIMESTAMP, HEADER_NONCE, HEADER_SIGNATURE):
            headers = self.signed()
            del headers[name]
            self.assertEqual(reason_of(headers=headers), "missing_headers", name)
        self.assertEqual(reason_of(headers={}), "missing_headers")
        headers = self.signed()
        headers[HEADER_NONCE] = "short"
        self.assertEqual(reason_of(headers=headers), "bad_format")
        headers = self.signed()
        headers[HEADER_NONCE] = "has.dots.in.it.not.allowed"
        self.assertEqual(reason_of(headers=headers), "bad_format")
        headers = self.signed()
        headers[HEADER_TIMESTAMP] = "12abc"
        self.assertEqual(reason_of(headers=headers), "bad_format")

    def test_replay_is_rejected(self):
        nonces = NonceCache()
        headers = self.signed()
        self.assertIsNone(reason_of(headers=headers, nonces=nonces))
        self.assertEqual(reason_of(headers=headers, nonces=nonces), "replay")

    def test_same_nonce_with_other_content_is_also_rejected(self):
        nonces = NonceCache()
        first = self.signed(nonce="n" * 24)
        second = self.signed(body=b"different", nonce="n" * 24)
        self.assertIsNone(reason_of(headers=first, nonces=nonces))
        self.assertEqual(reason_of(headers=second, body=b"different", nonces=nonces), "replay")

    def test_bad_requests_do_not_use_up_nonces(self):
        nonces = NonceCache()
        headers = self.signed(nonce="x" * 24)
        self.assertEqual(reason_of(headers=headers, body=b"tampered", nonces=nonces), "bad_signature")
        self.assertIsNone(reason_of(headers=headers, nonces=nonces))  # the real one still works

    def test_every_request_gets_a_fresh_nonce(self):
        self.assertNotEqual(self.signed()[HEADER_NONCE], self.signed()[HEADER_NONCE])

    def test_empty_secret_never_verifies(self):
        headers = sign_request("", "POST", "/x", b"", now=NOW)
        self.assertEqual(reason_of(headers=headers, secret=""), "not_configured")

    def test_nonce_cache_forgets_after_its_time_and_never_overflows_silently(self):
        cache = NonceCache(ttl_seconds=10, max_entries=4)
        self.assertTrue(cache.use("a" * 16, 100))
        self.assertFalse(cache.use("a" * 16, 105))
        self.assertTrue(cache.use("a" * 16, 111))  # forgotten after ttl
        for i in range(3):
            self.assertTrue(cache.use(f"{i}" * 16, 111))
        with self.assertRaises(SignatureError):  # full of still-valid nonces: refuse rather than forget one
            cache.use("z" * 16, 112)


if __name__ == "__main__":
    unittest.main()

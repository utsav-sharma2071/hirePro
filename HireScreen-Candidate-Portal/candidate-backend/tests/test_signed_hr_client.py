"""SignedHrClient against a real (tiny, standard-library) HTTP server that checks signatures like HR will.
Plain unittest style: runs with pytest or `python -m unittest`."""
import json
import tempfile
import threading
import time
import unittest
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from app.hr_client import HrUnavailable, SignedHrClient, build_multipart
from app.hr_signing import NonceCache, SignatureError, verify_request

SECRET = "shared-secret-for-tests-0123456789"


class FakeHrServer:
    """Behaves like the HR integration API: verifies every signature, then answers."""

    def __init__(self, secret=SECRET):
        self.secret = secret
        self.nonces = NonceCache()
        self.jobs = [{"id": "REQ-1", "title": "Engineer"}]
        self.applications = {}  # applicationRef -> {"hrId", "payload", "file_name", "file_bytes"}
        self.changes = []
        self.seen_queries = []
        self.mode = "normal"  # normal | slow | redirect | junk | error | no_id
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, status, data, raw=None):
                body = raw if raw is not None else json.dumps(data).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _handle(self):
                try:
                    self._handle_request()
                except (BrokenPipeError, ConnectionResetError):
                    pass  # the client gave up (e.g. a timeout test); nothing to report

            def _handle_request(self):
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length) if length else b""
                if outer.mode == "slow":
                    time.sleep(1.5)
                if outer.mode == "redirect":
                    self.send_response(302)
                    self.send_header("Location", "http://127.0.0.1:1/elsewhere")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if outer.mode == "junk":
                    return self._send(200, None, raw=b"<html>not json</html>")
                if outer.mode == "error":
                    return self._send(500, {"detail": "boom with secret " + outer.secret})
                try:
                    verify_request(outer.secret, dict(self.headers), self.command, self.path, body, outer.nonces)
                except SignatureError as exc:
                    return self._send(401, {"code": "BAD_SIGNATURE", "reason": exc.reason})
                url = urlsplit(self.path)
                if self.command == "GET" and url.path == "/integration/jobs":
                    return self._send(200, outer.jobs)
                if self.command == "GET" and url.path == "/integration/status-changes":
                    outer.seen_queries.append(parse_qs(url.query))
                    since = (parse_qs(url.query).get("since") or [""])[0]
                    return self._send(200, [c for c in outer.changes if c["changedAt"] >= since])
                if self.command == "POST" and url.path == "/integration/applications":
                    message = BytesParser(policy=policy.default).parsebytes(
                        b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + body
                    )
                    parts = {part.get_param("name", header="content-disposition"): part for part in message.iter_parts()}
                    payload = json.loads(parts["payload"].get_content())
                    resume = parts["resume"]
                    ref = payload["applicationRef"]
                    if ref not in outer.applications:
                        outer.applications[ref] = {
                            "hrId": f"HR-{len(outer.applications) + 1}", "payload": payload,
                            "file_name": resume.get_filename(), "file_bytes": resume.get_content(),
                            "file_type": resume.get_content_type(),
                        }
                    if outer.mode == "no_id":
                        return self._send(200, {})
                    return self._send(200, {"hrCandidateId": outer.applications[ref]["hrId"]})
                self._send(404, {"detail": "no such page"})

            do_GET = do_POST = _handle

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=lambda: self.httpd.serve_forever(poll_interval=0.02), daemon=True).start()

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()


class SignedClientTests(unittest.TestCase):
    def setUp(self):
        self.hr = FakeHrServer()
        self.addCleanup(self.hr.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.client = SignedHrClient(self.hr.url, SECRET, timeout=5)

    def resume(self, data=b"%PDF-1.4\r\n--hsboundary--\r\n\x00\xff binary \r\n%%EOF", name="stored.pdf"):
        path = Path(self.tmp.name) / name
        path.write_bytes(data)
        return path

    def payload(self, ref="HS-APP-10001"):
        return {"applicationRef": ref, "source": "Candidate Applied", "jobId": "REQ-1",
                "candidate": {"fullName": "Rahul Verma", "email": "r@example.com"},
                "answers": {"totalExperience": "5 years"}, "resume": {"fileName": "my cv.pdf", "type": "pdf"}}

    def test_fetch_jobs(self):
        self.assertEqual(self.client.fetch_jobs(), [{"id": "REQ-1", "title": "Engineer"}])

    def test_wrong_secret_is_refused_by_hr(self):
        client = SignedHrClient(self.hr.url, "a-different-secret", timeout=5)
        with self.assertRaises(HrUnavailable) as caught:
            client.fetch_jobs()
        self.assertIn("401", str(caught.exception))

    def test_application_arrives_complete_with_the_exact_resume_bytes(self):
        data = b"%PDF-1.4\r\n--hsboundary--\r\n\x00\xff binary \r\n%%EOF"
        hr_id = self.client.submit_application(self.payload(), self.resume(data))
        self.assertEqual(hr_id, "HR-1")
        got = self.hr.applications["HS-APP-10001"]
        self.assertEqual(got["payload"]["candidate"]["email"], "r@example.com")
        self.assertEqual(got["payload"]["answers"], {"totalExperience": "5 years"})
        self.assertEqual(got["file_bytes"], data)
        self.assertEqual(got["file_name"], "my cv.pdf")
        self.assertEqual(got["file_type"], "application/pdf")

    def test_repeat_of_the_same_application_returns_the_same_hr_id(self):
        first = self.client.submit_application(self.payload(), self.resume())
        again = self.client.submit_application(self.payload(), self.resume())
        self.assertEqual(first, again)
        self.assertEqual(len(self.hr.applications), 1)
        other = self.client.submit_application(self.payload("HS-APP-10002"), self.resume())
        self.assertNotEqual(first, other)

    def test_dangerous_file_names_are_cleaned(self):
        payload = self.payload()
        payload["resume"]["fileName"] = 'x"\r\nContent-Type: evil/../../name.pdf'
        self.client.submit_application(payload, self.resume())
        name = self.hr.applications["HS-APP-10001"]["file_name"]
        self.assertNotIn("\r", name)
        self.assertNotIn('"', name)
        self.assertNotIn("/", name)

    def test_docx_gets_the_word_content_type(self):
        self.client.submit_application(self.payload(), self.resume(b"PK\x03\x04docx", "stored.docx"))
        self.assertIn("wordprocessingml", self.hr.applications["HS-APP-10001"]["file_type"])

    def test_missing_reference_or_file_is_refused_before_calling_hr(self):
        with self.assertRaises(HrUnavailable):
            self.client.submit_application({"jobId": "REQ-1"}, self.resume())
        with self.assertRaises(HrUnavailable):
            self.client.submit_application(self.payload(), Path(self.tmp.name) / "missing.pdf")
        self.assertEqual(self.hr.applications, {})

    def test_hr_answer_without_candidate_id_is_a_failure_so_it_is_retried(self):
        self.hr.mode = "no_id"
        with self.assertRaises(HrUnavailable):
            self.client.submit_application(self.payload(), self.resume())

    def test_status_changes_are_signed_including_the_since_value(self):
        self.hr.changes = [
            {"applicationRef": "HS-APP-10001", "hrStatus": "Shortlisted", "changedAt": "2026-11-30T10:00:00Z"},
            {"applicationRef": "HS-APP-10002", "hrStatus": "Rejected", "changedAt": "2026-11-30T11:00:00Z"},
        ]
        self.assertEqual(len(self.client.fetch_status_changes("")), 2)
        later = self.client.fetch_status_changes("2026-11-30T10:30:00Z")  # ":" must survive signing and encoding
        self.assertEqual([c["applicationRef"] for c in later], ["HS-APP-10002"])
        self.assertEqual(self.hr.seen_queries[-1], {"since": ["2026-11-30T10:30:00Z"]})

    def test_hr_down_is_reported_as_hr_unavailable(self):
        self.hr.stop()
        with self.assertRaises(HrUnavailable):
            self.client.fetch_jobs()
        with self.assertRaises(HrUnavailable):
            self.client.fetch_status_changes("")

    def test_slow_hr_times_out(self):
        self.hr.mode = "slow"
        client = SignedHrClient(self.hr.url, SECRET, timeout=0.3)
        with self.assertRaises(HrUnavailable):
            client.fetch_jobs()

    def test_redirects_are_not_followed(self):
        self.hr.mode = "redirect"
        with self.assertRaises(HrUnavailable) as caught:
            self.client.fetch_jobs()
        self.assertIn("302", str(caught.exception))

    def test_non_json_and_wrong_shape_answers_are_failures(self):
        self.hr.mode = "junk"
        with self.assertRaises(HrUnavailable):
            self.client.fetch_jobs()
        self.hr.mode = "normal"
        self.hr.jobs = {"not": "a list"}
        with self.assertRaises(HrUnavailable):
            self.client.fetch_jobs()

    def test_error_messages_never_contain_the_secret(self):
        self.hr.mode = "error"
        with self.assertRaises(HrUnavailable) as caught:
            self.client.fetch_jobs()
        self.assertNotIn(SECRET, str(caught.exception))
        self.assertIn("500", str(caught.exception))

    def test_every_call_uses_a_new_nonce_so_hr_never_sees_a_replay(self):
        for _ in range(5):
            self.client.fetch_jobs()  # a repeated nonce would be answered with 401 and raise

    def test_needs_both_address_and_secret(self):
        with self.assertRaises(ValueError):
            SignedHrClient("", SECRET)
        with self.assertRaises(ValueError):
            SignedHrClient(self.hr.url, "")

    def test_trailing_slash_in_base_url_is_fine(self):
        self.assertEqual(SignedHrClient(self.hr.url + "/", SECRET, timeout=5).fetch_jobs()[0]["id"], "REQ-1")


class MultipartTests(unittest.TestCase):
    def test_body_can_be_read_back_by_a_standard_parser(self):
        body, header = build_multipart({"payload": '{"a": "é"}'}, "resume", "cv.pdf", "application/pdf", b"\x00\x01data")
        message = BytesParser(policy=policy.default).parsebytes(b"Content-Type: " + header.encode() + b"\r\n\r\n" + body)
        parts = list(message.iter_parts())
        self.assertEqual(json.loads(parts[0].get_content()), {"a": "é"})
        self.assertEqual(parts[1].get_filename(), "cv.pdf")
        self.assertEqual(parts[1].get_content(), b"\x00\x01data")


if __name__ == "__main__":
    unittest.main()

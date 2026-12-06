"""End-to-end tests of the account endpoints (need: pip install -r requirements-dev.txt)."""
from app.security import hash_token


def verified_account(client, mailer, payload):
    assert client.post("/auth/signup", json=payload).status_code == 201
    assert client.post("/auth/verify-email", json={"token": mailer.last_token()}).status_code == 200


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_signup_sends_email_and_returns_sent_time(client, mailer, signup_payload):
    res = client.post("/auth/signup", json=signup_payload)
    assert res.status_code == 201
    body = res.json()
    assert body["email"] == "rahul@example.com" and body["sentAt"] > 0
    assert len(mailer.sent) == 1 and mailer.sent[0]["to"] == "rahul@example.com"
    assert "/verify-email/confirm?token=" in mailer.sent[0]["text"]


def test_signup_validation_errors(client):
    res = client.post("/auth/signup", json={"fullName": "", "email": "bad", "mobile": "1", "password": "x"})
    body = res.json()
    assert res.status_code == 400 and body["code"] == "VALIDATION_ERROR"
    assert set(body["fields"]) == {"fullName", "email", "mobile", "password"}


def test_signup_missing_body_fields_is_a_clean_error(client):
    res = client.post("/auth/signup", json={})
    assert res.status_code == 400 and res.json()["code"] == "VALIDATION_ERROR"


def test_login_before_verification_is_blocked(client, signup_payload):
    client.post("/auth/signup", json=signup_payload)
    res = client.post("/auth/login", json={"email": "rahul@example.com", "password": "Password1"})
    assert res.status_code == 403 and res.json()["code"] == "EMAIL_NOT_VERIFIED"


def test_full_signup_verify_login_me_flow(client, mailer, signup_payload):
    verified_account(client, mailer, signup_payload)
    res = client.post("/auth/login", json={"email": "RAHUL@example.com", "password": "Password1"})
    assert res.status_code == 200
    data = res.json()
    assert data["user"]["name"] == "Rahul Verma" and data["user"]["id"].startswith("HS-CAN-")
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {data['token']}"})
    assert me.status_code == 200 and me.json()["email"] == "rahul@example.com"


def test_me_requires_login(client):
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer nonsense"}).json()["code"] == "UNAUTHORIZED"


def test_verify_link_can_be_opened_twice(client, mailer, signup_payload):
    client.post("/auth/signup", json=signup_payload)
    token = mailer.last_token()
    assert client.post("/auth/verify-email", json={"token": token}).status_code == 200
    assert client.post("/auth/verify-email", json={"token": token}).status_code == 200


def test_bad_verify_token(client):
    res = client.post("/auth/verify-email", json={"token": "nope"})
    assert res.status_code == 400 and res.json()["code"] == "INVALID_TOKEN"


def test_wrong_password_and_unknown_email_look_the_same(client, mailer, signup_payload):
    verified_account(client, mailer, signup_payload)
    wrong = client.post("/auth/login", json={"email": "rahul@example.com", "password": "Wrong1234"})
    unknown = client.post("/auth/login", json={"email": "who@example.com", "password": "Password1"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_lockout_after_repeated_failures(client, mailer, signup_payload):
    verified_account(client, mailer, signup_payload)
    for _ in range(5):
        client.post("/auth/login", json={"email": "rahul@example.com", "password": "Wrong1234"})
    res = client.post("/auth/login", json={"email": "rahul@example.com", "password": "Password1"})
    assert res.status_code == 429 and res.json()["code"] == "TOO_MANY_ATTEMPTS"


def test_duplicate_verified_email_is_rejected(client, mailer, signup_payload):
    verified_account(client, mailer, signup_payload)
    res = client.post("/auth/signup", json=signup_payload)
    assert res.status_code == 409 and res.json()["code"] == "EMAIL_EXISTS"


def test_unverified_signup_can_be_redone_and_old_link_dies(client, mailer, signup_payload):
    client.post("/auth/signup", json=signup_payload)
    first = mailer.last_token()
    client.post("/auth/signup", json={**signup_payload, "password": "Another123"})
    second = mailer.last_token()
    assert client.post("/auth/verify-email", json={"token": first}).status_code == 400
    assert client.post("/auth/verify-email", json={"token": second}).status_code == 200
    ok = client.post("/auth/login", json={"email": "rahul@example.com", "password": "Another123"})
    assert ok.status_code == 200


def test_resend_verification(client, mailer, signup_payload):
    client.post("/auth/signup", json=signup_payload)
    res = client.post("/auth/resend-verification", json={"email": "rahul@example.com"})
    assert res.status_code == 200 and "sentAt" in res.json()
    assert len(mailer.sent) == 2
    # unknown email: same answer, no email
    assert client.post("/auth/resend-verification", json={"email": "who@example.com"}).status_code == 200
    assert len(mailer.sent) == 2


def test_forgot_and_reset_password(client, mailer, signup_payload):
    verified_account(client, mailer, signup_payload)
    sent_before = len(mailer.sent)
    assert client.post("/auth/forgot-password", json={"email": "who@example.com"}).json() == {"ok": True}
    assert len(mailer.sent) == sent_before  # unknown address: nothing sent, same reply

    old_token = client.post("/auth/login", json={"email": "rahul@example.com", "password": "Password1"}).json()["token"]
    assert client.post("/auth/forgot-password", json={"email": "rahul@example.com"}).json() == {"ok": True}
    assert len(mailer.sent) == sent_before + 1 and "/reset-password?token=" in mailer.sent[-1]["text"]
    reset = mailer.last_token()

    weak = client.post("/auth/reset-password", json={"token": reset, "password": "short"})
    assert weak.status_code == 400
    assert client.post("/auth/reset-password", json={"token": reset, "password": "NewPassword9"}).status_code == 200
    assert client.post("/auth/reset-password", json={"token": reset, "password": "NewPassword9"}).status_code == 400  # one use only

    assert client.post("/auth/login", json={"email": "rahul@example.com", "password": "Password1"}).status_code == 401
    assert client.post("/auth/login", json={"email": "rahul@example.com", "password": "NewPassword9"}).status_code == 200
    # the session from before the reset no longer works
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {old_token}"}).status_code == 401


def test_tokens_are_stored_hashed(client, mailer, signup_payload):
    client.post("/auth/signup", json=signup_payload)
    raw = mailer.last_token()
    from sqlalchemy import select
    from app.models import AuthToken
    session = client.app.state.session_factory()
    rows = session.scalars(select(AuthToken)).all()
    assert rows and all(r.token_hash != raw for r in rows) and rows[0].token_hash == hash_token(raw)
    session.close()


def test_security_headers_and_cors(client):
    res = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["access-control-allow-origin"] == "http://localhost:5173"
    other = client.get("/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in other.headers

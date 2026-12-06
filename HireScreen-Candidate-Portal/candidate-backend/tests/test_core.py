"""Tests for the pure-Python parts (no web server needed)."""
import jwt
import pytest

from app import security, validators
from app.config import ConfigError, load_settings
from app.emailer import password_reset_email, verification_email
from app.rate_limit import RateLimiter


def test_password_hash_roundtrip():
    stored = security.hash_password("Password1")
    assert stored.startswith("scrypt$")
    assert security.verify_password("Password1", stored)
    assert not security.verify_password("Password2", stored)
    assert not security.verify_password("Password1", "garbage")


def test_password_hashes_are_salted():
    assert security.hash_password("Password1") != security.hash_password("Password1")


def test_tokens_are_random_and_hashed():
    raw1, hash1 = security.new_token()
    raw2, _ = security.new_token()
    assert raw1 != raw2
    assert security.hash_token(raw1) == hash1
    assert raw1 not in hash1


def test_access_token_roundtrip_and_tamper():
    token = security.create_access_token("s" * 40, "HS-CAN-10001", 3, 5)
    payload = security.decode_access_token("s" * 40, token)
    assert payload["sub"] == "HS-CAN-10001" and payload["tv"] == 3
    with pytest.raises(jwt.PyJWTError):
        security.decode_access_token("x" * 40, token)
    with pytest.raises(jwt.PyJWTError):
        security.decode_access_token("s" * 40, token + "x")


def test_access_token_expired():
    token = security.create_access_token("s" * 40, "HS-CAN-10001", 0, -1)
    with pytest.raises(jwt.PyJWTError):
        security.decode_access_token("s" * 40, token)


def test_signup_validation_messages():
    ok = validators.validate_signup("Rahul Verma", "rahul@example.com", "98765 43210", "Password1")
    assert ok == {}
    bad = validators.validate_signup("", "nope", "12345", "short")
    assert set(bad) == {"fullName", "email", "mobile", "password"}
    assert validators.validate_password("longpassword") == validators.PASSWORD_RULE_MESSAGE
    assert validators.validate_password("abc12345") == ""


def test_mobile_normalising():
    assert validators.normalise_mobile("98765 43210") == "9876543210"
    assert validators.normalise_mobile("+91 98765 43210") == "9876543210"
    assert validators.validate_mobile("5876543210") != ""  # must start with 6-9


def test_email_normalising():
    assert validators.normalise_email("  Rahul.Verma@Example.COM ") == "rahul.verma@example.com"


def test_rate_limiter_window():
    now = [0.0]
    limiter = RateLimiter(clock=lambda: now[0])
    assert limiter.allow("k", 2, 10)
    assert limiter.allow("k", 2, 10)
    assert not limiter.allow("k", 2, 10)
    assert limiter.allow("other", 2, 10)
    now[0] = 11.0
    assert limiter.allow("k", 2, 10)


def test_config_dev_defaults_and_overrides(tmp_path):
    settings = load_settings(env_file=tmp_path / "missing.env")
    assert settings.secret_key  # temporary key is generated in development
    assert settings.cors_origins == ["http://localhost:5173"]
    env_file = tmp_path / ".env"
    env_file.write_text('FRONTEND_URL="http://localhost:3000/"\nSMTP_PORT=465\n# comment\n', encoding="utf-8")
    loaded = load_settings(env_file=env_file)
    assert loaded.cors_origins == ["http://localhost:3000"]
    assert loaded.smtp_port == 465


def test_postgres_connection_urls_use_psycopg_driver(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "DATABASE_URL=postgresql://pooled.example/db?sslmode=require\n"
        "DATABASE_URL_UNPOOLED=postgresql://direct.example/db?sslmode=require\n",
        encoding="utf-8",
    )

    loaded = load_settings(env_file=env_file)

    assert loaded.database_url == "postgresql+psycopg://pooled.example/db?sslmode=require"
    assert loaded.database_url_unpooled == "postgresql+psycopg://direct.example/db?sslmode=require"


def test_neon_local_env_overrides_backend_database_url(tmp_path, monkeypatch):
    from app import config

    backend_env = tmp_path / "backend.env"
    neon_env = tmp_path / ".env.local"
    backend_env.write_text("DATABASE_URL=sqlite:///./candidate.db\n", encoding="utf-8")
    neon_env.write_text(
        "DATABASE_URL=postgresql://pooled.example/db?sslmode=require\n"
        "DATABASE_URL_UNPOOLED=postgresql://direct.example/db?sslmode=require\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "ENV_FILE", backend_env)
    monkeypatch.setattr(config, "NEON_ENV_FILE", neon_env)

    loaded = config.load_settings(env_file=backend_env)

    assert loaded.database_url.startswith("postgresql+psycopg://pooled.")
    assert loaded.database_url_unpooled.startswith("postgresql+psycopg://direct.")


def test_config_production_requires_secrets(tmp_path):
    with pytest.raises(ConfigError):
        load_settings({"app_env": "production"}, env_file=tmp_path / "none.env")


def test_email_templates_contain_link_and_escape_name():
    subject, text, html_body = verification_email("<b>Ann</b>", "http://x/y?token=abc", 24)
    assert "http://x/y?token=abc" in text and "http://x/y?token=abc" in html_body
    assert "<b>Ann</b>" not in html_body and "&lt;b&gt;" in html_body
    assert "Verify" in subject
    assert "reset" in password_reset_email("Ann", "http://x/r?token=1", 60)[0].lower()

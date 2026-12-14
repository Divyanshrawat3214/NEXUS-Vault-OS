import pytest

from nexus_core.auth import AuthManager, AuthenticationError
from nexus_core.database import Database


def make_auth(tmp_path, **kwargs):
    db = Database(tmp_path / "nexus.sqlite3")
    db.initialize()
    return AuthManager(db, **kwargs)


def test_configure_and_authenticate_master_password(tmp_path):
    auth = make_auth(tmp_path)
    assert auth.is_configured() is False
    auth.configure_master_password("correct horse battery")
    assert auth.is_configured() is True
    session = auth.authenticate("correct horse battery")
    assert auth.is_session_valid(session.token)


def test_password_is_not_stored_in_database(tmp_path):
    auth = make_auth(tmp_path)
    auth.configure_master_password("correct horse battery")
    with auth.database.connection() as db:
        row = db.execute(
            "SELECT salt, verifier FROM master_credential WHERE singleton_id=1"
        ).fetchone()
    assert b"correct horse battery" not in row["salt"]
    assert b"correct horse battery" not in row["verifier"]


def test_rejects_short_or_duplicate_password(tmp_path):
    auth = make_auth(tmp_path)
    with pytest.raises(ValueError):
        auth.configure_master_password("short")
    auth.configure_master_password("correct horse battery")
    with pytest.raises(AuthenticationError):
        auth.configure_master_password("another correct password")


def test_wrong_password_and_lockout(tmp_path):
    auth = make_auth(tmp_path, max_failed_attempts=2, lockout_seconds=30)
    auth.configure_master_password("correct horse battery")
    with pytest.raises(AuthenticationError):
        auth.authenticate("wrong password")
    with pytest.raises(AuthenticationError):
        auth.authenticate("wrong password")
    with pytest.raises(AuthenticationError, match="locked"):
        auth.authenticate("correct horse battery")


def test_session_expiry_logout_and_invalidate_all(tmp_path):
    now = [1000.0]
    auth = make_auth(tmp_path, session_timeout_seconds=60, clock=lambda: now[0])
    auth.configure_master_password("correct horse battery")
    first = auth.authenticate("correct horse battery")
    second = auth.authenticate("correct horse battery")
    assert auth.is_session_valid(first.token)
    auth.logout(first.token)
    assert not auth.is_session_valid(first.token)
    now[0] += 61
    assert not auth.is_session_valid(second.token)
    third = auth.authenticate("correct horse battery")
    auth.invalidate_all_sessions()
    assert not auth.is_session_valid(third.token)


def test_unconfigured_authentication_fails(tmp_path):
    auth = make_auth(tmp_path)
    with pytest.raises(AuthenticationError, match="not been configured"):
        auth.authenticate("correct horse battery")

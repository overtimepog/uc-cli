"""Tests for uc_cli.auth — login, session persistence, logout."""
import json
import os
import tempfile

import pytest


@pytest.fixture
def cookie_dir():
    """Temp directory for cookie storage."""
    with tempfile.TemporaryDirectory() as d:
        yield d


@pytest.fixture
def cookie_path(cookie_dir):
    return os.path.join(cookie_dir, "cookies.json")


class TestSessionPersistence:
    """Save/load cookies to disk."""

    def test_save_and_load_cookies(self, cookie_path, monkeypatch):
        """Cookies saved to disk should be loadable."""
        from uc_cli.auth import save_cookies, load_cookies
        import uc_cli.auth as auth_mod

        monkeypatch.setattr(auth_mod, "COOKIE_PATH", cookie_path)

        # Start with a session
        from uc_cli.scraper import _get_session, _reset_session
        _reset_session()
        session = _get_session()

        # Set a fake cookie
        session.cookies.set("bb_sessionhash", "test123", domain=".unknowncheats.me")
        session.cookies.set("bb_userid", "42", domain=".unknowncheats.me")

        # Save
        save_cookies(session)
        assert os.path.exists(cookie_path)

        # Load into a fresh session
        _reset_session()
        session2 = _get_session()
        load_cookies(session2)

        assert session2.cookies.get("bb_sessionhash", domain=".unknowncheats.me") == "test123"
        assert session2.cookies.get("bb_userid", domain=".unknowncheats.me") == "42"

    def test_load_nonexistent_file(self, cookie_path, monkeypatch):
        """Loading when no cookie file exists should not crash."""
        from uc_cli.auth import load_cookies
        import uc_cli.auth as auth_mod

        monkeypatch.setattr(auth_mod, "COOKIE_PATH", cookie_path)

        from uc_cli.scraper import _get_session, _reset_session
        _reset_session()
        session = _get_session()
        load_cookies(session)  # should not raise

    def test_clear_cookies(self, cookie_path, monkeypatch):
        """clear_cookies removes the cookie file."""
        from uc_cli.auth import save_cookies, clear_cookies
        import uc_cli.auth as auth_mod

        monkeypatch.setattr(auth_mod, "COOKIE_PATH", cookie_path)

        from uc_cli.scraper import _get_session, _reset_session
        _reset_session()
        session = _get_session()
        session.cookies.set("bb_sessionhash", "test", domain=".unknowncheats.me")
        save_cookies(session)
        assert os.path.exists(cookie_path)

        clear_cookies()
        assert not os.path.exists(cookie_path)


class TestLoginFlow:
    """Login/logout logic."""

    def test_grab_security_token(self):
        """Extract the 's' token from a login page."""
        from uc_cli.auth import _grab_security_token

        html = '<form action="login.php"><input name="s" value="abc123token"/></form>'
        token = _grab_security_token(html)
        assert token == "abc123token"

    def test_grab_security_token_missing(self):
        """Return empty string if no token found."""
        from uc_cli.auth import _grab_security_token

        assert _grab_security_token("<html></html>") == ""
        assert _grab_security_token("") == ""

    def test_is_logged_in_positive(self):
        """Detect logged-in state from HTML."""
        from uc_cli.auth import is_logged_in

        html = '<html><body>Welcome, Tboss12310.<a href="logout.php">Log Out</a></body></html>'
        assert is_logged_in(html) is True

    def test_is_logged_in_negative(self):
        """Detect not-logged-in state."""
        from uc_cli.auth import is_logged_in

        html = '<html><body><form action="login.php">User Name:</form></body></html>'
        assert is_logged_in(html) is False

    def test_login_and_check(self, cookie_path, monkeypatch):
        """Full login flow with mocked HTTP."""
        from uc_cli.auth import login, is_logged_in, clear_cookies
        import uc_cli.auth as auth_mod

        monkeypatch.setattr(auth_mod, "COOKIE_PATH", cookie_path)
        clear_cookies()

        # Simulate: the scraper session's .get() returns login form first,
        # then logged-in page after POST
        call_count = [0]

        def fake_get(url, **kwargs):
            call_count[0] += 1
            # First call: GET for token (login page)
            if call_count[0] == 1:
                from requests import Response
                r = Response()
                r.status_code = 200
                r._content = b'<form action="login.php"><input name="s" value="tok123"/></form>'
                return r
            # Second call: POST to login — returns logged-in page
            from requests import Response
            r = Response()
            r.status_code = 200
            r._content = b'<html>Welcome, Tboss12310.<a href="logout.php">Log Out</a></html>'
            # Set some auth cookies
            r.cookies.set("bb_sessionhash", "sess123", domain=".unknowncheats.me")
            r.cookies.set("bb_userid", "42", domain=".unknowncheats.me")
            return r

        from uc_cli.scraper import _get_session, _reset_session
        _reset_session()
        session = _get_session()
        monkeypatch.setattr(session, "get", fake_get)
        monkeypatch.setattr(session, "post", fake_get)

        result = login("testuser", "testpass")
        assert result is True

    def test_login_failure(self, cookie_path, monkeypatch):
        """Failed login returns False."""
        from uc_cli.auth import login
        import uc_cli.auth as auth_mod

        monkeypatch.setattr(auth_mod, "COOKIE_PATH", cookie_path)

        from uc_cli.scraper import _get_session, _reset_session
        _reset_session()
        session = _get_session()

        call_count = [0]

        def fake_get(url, **kwargs):
            call_count[0] += 1
            from requests import Response
            r = Response()
            r.status_code = 200
            if call_count[0] == 1:
                r._content = b'<form><input name="s" value="tok"/></form>'
            return r

        def fake_post(url, **kwargs):
            from requests import Response
            r = Response()
            r.status_code = 200
            r._content = b'<html>Invalid username or password</html>'
            return r

        monkeypatch.setattr(session, "get", fake_get)
        monkeypatch.setattr(session, "post", fake_post)

        result = login("baduser", "badpass")
        assert result is False


class TestWhoAmI:
    """Extract username from logged-in page."""

    def test_extract_username(self):
        from uc_cli.auth import extract_username

        html = '<html><body>Welcome, <strong>Tboss12310</strong>.</body></html>'
        assert extract_username(html) == "Tboss12310"

    def test_extract_username_not_logged_in(self):
        from uc_cli.auth import extract_username

        html = '<html><body><form>User Name:<input/></form></body></html>'
        assert extract_username(html) is None

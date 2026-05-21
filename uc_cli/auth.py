"""Authentication for unknowncheats.me — login, session persistence, logout."""
import json
import os
import re
from pathlib import Path

from bs4 import BeautifulSoup

COOKIE_PATH = os.path.join(Path.home(), ".config", "uc-cli", "cookies.json")

# ---------------------------------------------------------------------------
# Session persistence
# ---------------------------------------------------------------------------


def save_cookies(session) -> None:
    """Save session cookies to disk."""
    os.makedirs(os.path.dirname(COOKIE_PATH), exist_ok=True)
    cookies = session.cookies.get_dict()
    with open(COOKIE_PATH, "w") as f:
        json.dump(cookies, f, indent=2)


def load_cookies(session) -> None:
    """Load cookies from disk into session. No-op if file missing."""
    if not os.path.exists(COOKIE_PATH):
        return
    with open(COOKIE_PATH) as f:
        cookies = json.load(f)
    for name, value in cookies.items():
        session.cookies.set(name, value, domain=".unknowncheats.me")


def clear_cookies() -> None:
    """Remove saved cookies (logout)."""
    if os.path.exists(COOKIE_PATH):
        os.remove(COOKIE_PATH)


# ---------------------------------------------------------------------------
# Login / logout
# ---------------------------------------------------------------------------


def _grab_security_token(html: str) -> str:
    """Extract the 's' CSRF token from a login page."""
    soup = BeautifulSoup(html, "lxml")
    inp = soup.select_one("input[name='s']")
    if inp:
        return inp.get("value", "")
    return ""


def is_logged_in(html: str) -> bool:
    """Check if the page HTML indicates we're logged in."""
    # Post-login redirect page
    if "Thank you for logging in" in html:
        return True
    # Navbar: "Log Out" link or "logout.php"
    if "Log Out" in html:
        return True
    if "logout.php" in html:
        return True
    if re.search(r"Welcome,?\s+\w+", html):
        return True
    # Not-logged-in pages have a login form
    return False


def extract_username(html: str) -> str | None:
    """Extract username from a logged-in page."""
    # "Thank you for logging in, Username."
    match = re.search(r"Thank you for logging in,?\s*(\w+)", html)
    if match:
        return match.group(1)
    # "Log Out Username" in the logout link
    match = re.search(r"Log\s*Out\s+(\w+)", html)
    if match:
        return match.group(1)
    # "Welcome, <strong>Username</strong>" or "Welcome, Username"
    match = re.search(r"Welcome,?\s*(?:<[^>]+>)*(\w+)(?:</[^>]+>)*", html)
    if match:
        return match.group(1)
    return None


def login(username: str, password: str) -> bool:
    """Log into unknowncheats.me. Returns True on success.

    Saves cookies to disk so future sessions are authenticated.
    """
    from .scraper import _get_session

    session = _get_session()

    # Step 1: GET the homepage to grab the security token
    resp = session.get("https://www.unknowncheats.me/forum/index.php")
    html = resp.text
    token = _grab_security_token(html)

    if not token:
        return False

    # Step 2: POST login
    data = {
        "vb_login_username": username,
        "vb_login_password": password,
        "s": token,
        "securitytoken": "guest",
        "do": "login",
        "cookieuser": "1",
        "vb_login_md5password": "",
        "vb_login_md5password_utf": "",
    }
    resp = session.post("https://www.unknowncheats.me/forum/login.php", data=data)

    # Step 3: Check success — logged-in page won't have login form
    if is_logged_in(resp.text):
        save_cookies(session)
        return True

    return False


def logout() -> None:
    """Log out by clearing saved cookies."""
    from .scraper import _reset_session

    clear_cookies()
    _reset_session()

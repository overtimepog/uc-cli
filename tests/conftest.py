"""Shared test fixtures for uc-cli tests."""
import pytest
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def forum_html():
    """HTML of a forum listing page (Anti-Cheat Bypass)."""
    return (FIXTURES / "forum_page.html").read_text(encoding="utf-8")


@pytest.fixture
def thread_html():
    """HTML of a single thread page with posts."""
    return (FIXTURES / "thread_page.html").read_text(encoding="utf-8")


@pytest.fixture
def home_html():
    """HTML of the UC homepage (forum index)."""
    return (FIXTURES / "home_page.html").read_text(encoding="utf-8")


@pytest.fixture
def search_html():
    """HTML of a search results page."""
    return (FIXTURES / "search_page.html").read_text(encoding="utf-8")

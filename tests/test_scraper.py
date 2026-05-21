"""Tests for uc_cli.scraper — the HTML parsing layer."""
import pytest
from bs4 import BeautifulSoup


# Import will fail until we create the module — that's intentional (TDD RED)
def test_parse_forums_from_home(home_html):
    """Extract forum categories and sub-forums from the homepage."""
    from uc_cli.scraper import parse_forums

    forums = parse_forums(home_html)

    assert len(forums) >= 2, "Should find at least 2 forums"
    assert any(f["name"] == "Anti-Cheat Bypass" for f in forums)
    assert any(f["name"] == "Counter-Strike 2" for f in forums)

    # Check structure of first forum
    ac_bypass = next(f for f in forums if f["name"] == "Anti-Cheat Bypass")
    assert ac_bypass["url"] == "anti-cheat-bypass/"
    assert ac_bypass["threads"] == 234567
    assert ac_bypass["posts"] == 15234
    assert "Bypass" in ac_bypass["description"]


def test_parse_threads_from_forum(forum_html):
    """Extract thread listing from a forum page."""
    from uc_cli.scraper import parse_threads

    threads = parse_threads(forum_html)

    assert len(threads) == 3
    assert threads[0]["id"] == "333662"
    assert threads[0]["title"] == "All methods of retrieving unique identifiers(HWIDs) on your PC"
    assert threads[0]["author"] == "Billbob897"
    assert threads[0]["replies"] == 42
    assert threads[0]["views"] == 15234

    assert threads[1]["id"] == "753248"
    assert threads[1]["title"] == "SteelSeries Sonar"
    assert threads[1]["author"] == "visorhyper"
    assert threads[1]["replies"] == 8


def test_parse_posts_from_thread(thread_html):
    """Extract posts from a thread page."""
    from uc_cli.scraper import parse_thread

    thread = parse_thread(thread_html)

    assert thread["title"] == "[Release] SteelSeries Sonar"
    assert thread["forum"] == "Anti-Cheat Bypass"
    assert len(thread["posts"]) == 3

    # First post (OP)
    op = thread["posts"][0]
    assert op["author"] == "visorhyper"
    assert op["author_title"] == "Posting Legend"
    assert op["join_date"] == "Jan 2024"
    assert op["post_count"] == "1,234"
    assert "FindWindowA" in op["content"]
    assert "public P2Cs" in op["content"]

    # Second post
    p2 = thread["posts"][1]
    assert p2["author"] == "prodyhis"

    # Third post should have a quote
    p3 = thread["posts"][2]
    assert p3["author"] == "crillmail"
    assert "not ud on folk" in p3["content"]


def test_parse_threads_empty():
    """Handle forum page with no threads gracefully."""
    from uc_cli.scraper import parse_threads

    empty_html = "<html><body><div class='threadlist'></div></body></html>"
    threads = parse_threads(empty_html)
    assert threads == []


def test_parse_forums_empty():
    """Handle homepage with no forums gracefully."""
    from uc_cli.scraper import parse_forums

    empty_html = "<html><body></body></html>"
    forums = parse_forums(empty_html)
    assert forums == []


def test_parse_thread_no_posts():
    """Handle thread page with no posts."""
    from uc_cli.scraper import parse_thread

    minimal = "<html><head><title>Empty Thread</title></head><body></body></html>"
    thread = parse_thread(minimal)
    assert thread["title"] == "Empty Thread"
    assert thread["posts"] == []


def test_search_results(search_html):
    """Extract search result threads."""
    from uc_cli.scraper import parse_search

    results = parse_search(search_html)

    assert len(results) == 2
    assert results[0]["id"] == "752752"
    assert results[0]["title"] == "GPU Spoof"
    assert results[0]["forum"] == "Anti-Cheat Bypass"
    assert results[0]["author"] == "gpuhacker"
    assert results[0]["replies"] == 23

    # Second result has highlighted text — title should strip tags
    assert "Modern" in results[1]["title"]
    assert "highlight" not in results[1]["title"].lower()

"""Tests for the uc CLI interface."""
import pytest
from click.testing import CliRunner


@pytest.fixture
def runner():
    return CliRunner()


@pytest.fixture(autouse=True)
def _patch_scraper(monkeypatch, home_html, forum_html, thread_html, search_html):
    """Auto-patch scraper functions to return fixture data.

    Individual tests can override with their own monkeypatch if needed.
    """
    import uc_cli.cli

    # Map URL patterns to fixture HTML
    def _fetch(url):
        if "printthread" in url or ".html" in url:
            return thread_html
        if url.endswith("/"):
            return forum_html
        return home_html

    monkeypatch.setattr(uc_cli.cli.scraper, "fetch_page", _fetch)
    monkeypatch.setattr(uc_cli.cli.scraper, "search_forum", lambda q: search_html)


def test_cli_help(runner):
    """CLI should show help text."""
    from uc_cli.cli import cli

    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "unknowncheats" in result.output.lower()


def test_forums_command(runner, home_html, monkeypatch):
    """uc forums should list forum categories."""
    from uc_cli.cli import cli
    import uc_cli.cli

    monkeypatch.setattr(uc_cli.cli.scraper, "fetch_page", lambda url: home_html)

    result = runner.invoke(cli, ["forums"])
    assert result.exit_code == 0
    assert "Anti-Cheat Bypass" in result.output
    assert "Counter-Strike 2" in result.output
    assert "Valorant" in result.output


def test_threads_command(runner, forum_html, monkeypatch):
    """uc threads <forum> should list threads."""
    from uc_cli.cli import cli
    import uc_cli.cli

    monkeypatch.setattr(uc_cli.cli.scraper, "fetch_page", lambda url: forum_html)

    result = runner.invoke(cli, ["threads", "anti-cheat-bypass"])
    assert result.exit_code == 0
    assert "All methods of retrieving" in result.output
    assert "visorhyper" in result.output
    assert "SteelSeries Sonar" in result.output


def test_thread_command(runner, thread_html, monkeypatch):
    """uc thread <id> should show thread with posts."""
    from uc_cli.cli import cli
    import uc_cli.cli

    monkeypatch.setattr(uc_cli.cli.scraper, "fetch_page", lambda url: thread_html)

    result = runner.invoke(cli, ["thread", "753248"])
    assert result.exit_code == 0
    assert "SteelSeries Sonar" in result.output
    assert "visorhyper" in result.output
    assert "prodyhis" in result.output
    assert "FindWindowA" in result.output


def test_thread_command_by_url(runner, thread_html, monkeypatch):
    """uc thread <url> should also work with full URLs."""
    from uc_cli.cli import cli
    import uc_cli.cli

    monkeypatch.setattr(uc_cli.cli.scraper, "fetch_page", lambda url: thread_html)

    result = runner.invoke(
        cli,
        ["thread", "https://www.unknowncheats.me/forum/anti-cheat-bypass/753248-steelseries-sonar.html"],
    )
    assert result.exit_code == 0
    assert "SteelSeries Sonar" in result.output


def test_search_command(runner, search_html, monkeypatch):
    """uc search <query> should return results."""
    from uc_cli.cli import cli
    import uc_cli.cli

    monkeypatch.setattr(uc_cli.cli.scraper, "search_forum", lambda query: search_html)

    result = runner.invoke(cli, ["search", "gpu spoof"])
    assert result.exit_code == 0
    assert "GPU Spoof" in result.output


def test_invalid_forum(runner, monkeypatch):
    """Should show error gracefully for non-existent forum."""
    from uc_cli.cli import cli
    import uc_cli.cli

    monkeypatch.setattr(
        uc_cli.cli.scraper,
        "fetch_page",
        lambda url: "<html><body>Not Found</body></html>",
    )

    result = runner.invoke(cli, ["threads", "nonexistent-forum"])
    assert result.exit_code == 0
    assert "No threads found" in result.output


def test_fetch_error_graceful(runner, monkeypatch):
    """CLI should handle network errors gracefully."""
    from uc_cli.cli import cli
    import uc_cli.cli

    def _fail(url):
        raise ConnectionError("Network down")

    monkeypatch.setattr(uc_cli.cli.scraper, "fetch_page", _fail)

    result = runner.invoke(cli, ["forums"])
    assert result.exit_code == 0
    assert "Error" in result.output

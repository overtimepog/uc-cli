"""Click CLI for unknowncheats.me — browse forums, threads, and search."""
import re
import textwrap

import click

from . import scraper


def _extract_thread_id(value: str) -> str:
    """Extract thread ID from a URL or return the value if already an ID."""
    value = value.strip().rstrip("/")

    # Full URL: https://www.unknowncheats.me/forum/section/NNNNN-slug.html
    match = re.search(r"/(\d+)-[^/]*\.html$", value)
    if match:
        return match.group(1)

    # Already a numeric ID
    if value.isdigit():
        return value

    raise click.BadParameter(f"Cannot extract thread ID from: {value}")


def _build_thread_url(thread_id: str) -> str:
    """Build a best-guess thread URL from an ID alone."""
    return f"https://www.unknowncheats.me/forum/showthread.php?t={thread_id}"


def _print_thread(thread: dict) -> None:
    """Print a thread with its posts to the terminal."""
    click.echo()
    click.secho(f"  {thread['title']}", fg="cyan", bold=True)
    if thread.get("forum"):
        click.echo(f"  Forum: {thread['forum']}")
    click.echo(f"  Posts: {len(thread['posts'])}")
    click.echo()

    for i, post in enumerate(thread["posts"], 1):
        author = post.get("author", "Unknown")
        date = post.get("date", "")
        content = post.get("content", "")

        width = 100
        try:
            width = min(100, click.get_terminal_size()[0] - 4)
        except Exception:
            pass

        click.secho(f"── #{i}  {author}", fg="yellow")
        if date:
            click.echo(f"     {date}")
        if post.get("author_title"):
            click.echo(
                f"     {post['author_title']}"
                f"  |  Posts: {post.get('post_count', '?')}"
            )

        click.echo()
        for para in content.split("\n"):
            para = para.strip()
            if not para:
                continue
            if len(para) > width:
                para = textwrap.fill(para, width=width)
            click.echo(f"  {para}")
        click.echo()


# ---------------------------------------------------------------------------
# CLI group
# ---------------------------------------------------------------------------


@click.group()
@click.version_option(version="0.1.0", prog_name="uc")
def cli():
    """uc — browse unknowncheats.me from the terminal.

    Commands:

      forums              List forum categories

      threads <forum>     List threads in a forum

      thread <id|url>     View a thread and its posts

      search <query>      Search the forum
    """
    pass


@cli.command()
def forums():
    """List all forum categories and sub-forums."""
    click.echo("Fetching forum list from unknowncheats.me...")
    try:
        html = scraper.fetch_page("index.php")
    except Exception as e:
        click.secho(f"Error fetching forums: {e}", fg="red")
        return

    forum_list = scraper.parse_forums(html)

    if not forum_list:
        click.secho("No forums found.", fg="yellow")
        return

    for f in forum_list:
        click.secho(f"  {f['name']}", fg="cyan", bold=True)
        click.echo(f"    {f['description']}")
        click.echo(f"    Threads: {f['threads']:,}  |  Posts: {f['posts']:,}")
        click.echo(f"    URL: /{f['url']}")
        click.echo()


@cli.command()
@click.argument("forum_name")
def threads(forum_name):
    """List threads in a forum section.

    FORUM_NAME: the URL path segment (e.g. 'anti-cheat-bypass')
    """
    forum_name = forum_name.strip("/")
    url = f"{forum_name}/"

    click.echo(f"Fetching threads from {forum_name}...")
    try:
        html = scraper.fetch_page(url)
    except Exception as e:
        click.secho(f"Error fetching forum: {e}", fg="red")
        return

    thread_list = scraper.parse_threads(html)

    if not thread_list:
        click.secho(f"No threads found in '{forum_name}'.", fg="yellow")
        return

    click.echo()
    for t in thread_list:
        title = t["title"]
        if len(title) > 80:
            title = title[:77] + "..."

        click.secho(f"  [{t['id']}] {title}", fg="cyan")
        meta_parts = [f"by {t['author']}"] if t["author"] else []
        if t["replies"]:
            meta_parts.append(f"{t['replies']} replies")
        if t["views"]:
            meta_parts.append(f"{t['views']:,} views")
        click.echo(f"       {'  |  '.join(meta_parts)}")
    click.echo()


@cli.command()
@click.argument("thread_ref")
def thread(thread_ref):
    """View a thread and its posts.

    THREAD_REF: thread ID, thread URL, or path (e.g. 753248 or
    https://www.unknowncheats.me/forum/section/753248-slug.html)
    """
    thread_id = _extract_thread_id(thread_ref)

    # Build URL: try printthread endpoint first
    url = _build_thread_url(thread_id)

    click.echo(f"Fetching thread #{thread_id}...")
    html = None
    try:
        html = scraper.fetch_page(url)
    except Exception:
        # Fallback: if the user gave a URL, use it directly
        if thread_ref.startswith("http"):
            try:
                html = scraper.fetch_page(thread_ref)
            except Exception as e:
                click.secho(f"Error fetching thread: {e}", fg="red")
                return
        else:
            click.secho(
                f"Error fetching thread #{thread_id} (not found or private)",
                fg="red",
            )
            return

    data = scraper.parse_thread(html)

    if not data.get("posts"):
        click.secho("No posts found (thread may be empty or removed).", fg="yellow")
        return

    _print_thread(data)


@cli.command()
@click.argument("query")
def search(query):
    """Search unknowncheats.me for threads."""
    click.echo(f"Searching for: {query}")
    try:
        html = scraper.search_forum(query)
    except Exception as e:
        click.secho(f"Error searching: {e}", fg="red")
        return

    results = scraper.parse_search(html)

    if not results:
        click.secho("No results found.", fg="yellow")
        return

    click.echo()
    for r in results:
        click.secho(f"  [{r['id']}] {r['title']}", fg="cyan")
        meta = []
        if r["forum"]:
            meta.append(r["forum"])
        if r["author"]:
            meta.append(f"by {r['author']}")
        if r["replies"]:
            meta.append(f"{r['replies']} replies")
        click.echo(f"       {'  |  '.join(meta)}")
    click.echo()


# ---------------------------------------------------------------------------
# Auth commands
# ---------------------------------------------------------------------------


@cli.command()
@click.option("--username", "-u", prompt=True, help="UC username")
@click.option("--password", "-p", prompt=True, hide_input=True, help="UC password")
def login(username, password):
    """Log into unknowncheats.me. Session persists across CLI invocations."""
    from . import auth

    click.echo("Logging in...")
    try:
        success = auth.login(username, password)
    except Exception as e:
        click.secho(f"Login error: {e}", fg="red")
        return

    if success:
        click.secho(f"Logged in as {username}.", fg="green")
    else:
        click.secho("Login failed. Check username/password.", fg="red")


@cli.command()
def logout():
    """Log out and clear saved session."""
    from . import auth

    auth.logout()
    click.secho("Logged out.", fg="yellow")


@cli.command()
def whoami():
    """Check login status and show current user."""
    from . import auth

    try:
        html = scraper.fetch_page("index.php")
    except Exception as e:
        click.secho(f"Error: {e}", fg="red")
        return

    if auth.is_logged_in(html):
        username = auth.extract_username(html)
        if username:
            click.secho(f"Logged in as {username}", fg="green")
        else:
            click.secho("Logged in (username not detected)", fg="green")
    else:
        click.secho("Not logged in.", fg="yellow")


def main():
    """Entry point."""
    cli(prog_name="uc")

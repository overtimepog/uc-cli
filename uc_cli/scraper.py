"""HTML parsing and network fetching for unknowncheats.me."""
import re
from bs4 import BeautifulSoup

BASE_URL = "https://www.unknowncheats.me/forum/"

# Cloudscraper session (lazy-init) — bypasses Cloudflare anti-bot
_scraper_session = None


def _get_session():
    """Return a cloudscraper session, creating it on first call.

    Loads saved cookies for authenticated sessions.
    Falls back to plain requests if cloudscraper is not installed.
    """
    global _scraper_session
    if _scraper_session is not None:
        return _scraper_session
    try:
        import cloudscraper

        _scraper_session = cloudscraper.create_scraper(
            browser={"browser": "chrome", "platform": "windows", "mobile": False}
        )
    except ImportError:
        import requests

        _scraper_session = requests.Session()
        _scraper_session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/126.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        })

    # Auto-load saved cookies
    from .auth import load_cookies
    load_cookies(_scraper_session)

    return _scraper_session


def _reset_session():
    """Reset the global session (for logout)."""
    global _scraper_session
    _scraper_session = None


def fetch_page(url: str) -> str:
    """Fetch a page from unknowncheats.me and return HTML.

    If the URL is relative (no scheme), it's treated as relative to BASE_URL.
    Uses cloudscraper to bypass Cloudflare; falls back to plain requests.
    """
    if not url.startswith("http"):
        url = BASE_URL.rstrip("/") + "/" + url.lstrip("/")
    session = _get_session()
    resp = session.get(url, timeout=30)
    resp.raise_for_status()
    return resp.text


def search_forum(query: str) -> str:
    """Search unknowncheats.me and return HTML results page."""
    url = f"{BASE_URL}search.php"
    params = {"q": query, "do": "process"}
    session = _get_session()
    resp = session.get(url, params=params, timeout=30)
    resp.raise_for_status()
    return resp.text


# ---------------------------------------------------------------------------
# Parser functions
# ---------------------------------------------------------------------------


def parse_forums(html: str) -> list[dict]:
    """Parse the homepage and return a list of forum dicts.

    Each dict: {name, url, description, threads, posts}
    """
    soup = BeautifulSoup(html, "lxml")
    forums = []

    for row in soup.select("tr"):
        link = row.select_one("strong a")
        desc_el = row.select_one(".smallfont")
        if not link or not desc_el:
            continue

        # Get the name and URL
        name = link.get_text(strip=True)
        url = link.get("href", "")

        # Description is the first smallfont div
        description = desc_el.get_text(strip=True)

        # Thread/post counts are in adjacent cells
        cells = row.find_all("td")
        threads = 0
        posts = 0
        if len(cells) >= 4:
            # posts, threads are typically in cells[1] and cells[2]
            try:
                posts = int(cells[1].get_text(strip=True).replace(",", ""))
            except (ValueError, IndexError):
                pass
            try:
                threads = int(cells[2].get_text(strip=True).replace(",", ""))
            except (ValueError, IndexError):
                pass

        forums.append({
            "name": name,
            "url": url,
            "description": description,
            "threads": threads,
            "posts": posts,
        })

    return forums


def parse_threads(html: str) -> list[dict]:
    """Parse a forum page and return thread listing.

    Each dict: {id, title, author, replies, views}
    """
    soup = BeautifulSoup(html, "lxml")
    threads = []

    for link in soup.select("a[id^='thread_title_']"):
        thread_id = link["id"].replace("thread_title_", "")

        # Title: strip sticky/prefix tags; the link text is the raw title
        title = link.get_text(strip=True)

        # Find the parent row (tr) to get metadata
        row = link.find_parent("tr")
        author = ""
        replies = 0
        views = 0

        if row:
            cells = row.find_all("td")

            # Author: in the date cell — format "6th August 202502:25 PMbyzdtvbg"
            # Strategy: find the cell containing "by" after a date pattern
            # Exclude cells containing the thread title or "Sticky:" prefix
            for cell in cells:
                text = cell.get_text(strip=True)
                if cell.select_one("a[id^='thread_title_']"):
                    continue
                # Skip cells that contain "Sticky:" as standalone text (not author)
                if text.startswith("Sticky:"):
                    continue
                if "by" in text.lower():
                    # Extract author: everything after "by" (last occurrence)
                    parts = text.rsplit("by", 1)
                    if len(parts) == 2:
                        candidate = parts[1].strip()
                        # Filter out false positives like "Sticky" or HTML artifacts
                        if candidate.lower() not in ("sticky", ""):
                            author = candidate
                    break

            # Replies: find the cell with a pure number (no commas or small text)
            # Typically it's a cell with just a number like "336"
            for cell in cells:
                text = cell.get_text(strip=True)
                author_link = cell.select_one("a[href*='members/']")
                if author_link or cell.select_one("a[id^='thread_title_']"):
                    continue
                if text.isdigit():
                    if replies == 0:
                        replies = int(text)
                    elif views == 0 and int(text) > replies:
                        views = int(text)

        threads.append({
            "id": thread_id,
            "title": title,
            "author": author,
            "replies": replies,
            "views": views,
        })

    return threads


def parse_thread(html: str) -> dict:
    """Parse a thread page and return thread data with posts.

    Returns: {title, forum, posts: [{author, author_title, join_date,
              post_count, date, content}]}
    """
    soup = BeautifulSoup(html, "lxml")

    # Title from <title> or h1
    title = ""
    title_tag = soup.find("title")
    if title_tag:
        title = title_tag.get_text(strip=True)
    h1 = soup.select_one("h1.threadtitle, .threadtitle")
    if h1:
        title = h1.get_text(strip=True)

    # Forum from breadcrumb or meta
    forum = ""
    breadcrumb = soup.select(".navbar a")
    if len(breadcrumb) >= 3:
        forum = breadcrumb[-1].get_text(strip=True)
    if not forum:
        meta = soup.find("meta", property="article:section")
        if meta:
            forum = meta.get("content", "")

    # Posts
    posts = []
    for post_table in soup.select("table.tborder[id^='post']"):
        post = {}

        # Date: often in the first row before author/content rows
        all_rows = post_table.select("tr")
        if all_rows:
            row_text = all_rows[0].get_text(" ", strip=True)
            date_match = re.search(
                r"(\d{1,2}(?:st|nd|rd|th)?\s+\w+\s+\d{4}[,\s]+\d{1,2}:\d{2}\s*[AP]M)",
                row_text,
            )
            if date_match:
                post["date"] = date_match.group(1)

        # Author info (left column)
        user_cell = post_table.select_one("td.alt2")
        if user_cell:
            author_link = user_cell.select_one("a.bigusername")
            if author_link:
                post["author"] = author_link.get_text(strip=True)

            # Extract metadata from the full cell text (not individual smallfonts
            # since the real site mashes everything into one text block)
            cell_text = user_cell.get_text(" ", strip=True)

            # Author title: text between author name and "Join Date:" or "Posts:"
            author_name = post.get("author", "")
            if author_name and cell_text.startswith(author_name):
                rest = cell_text[len(author_name):].strip()
            else:
                rest = cell_text
            match = re.search(r"^(.+?)\s+(?:Join Date:|Posts:)", rest)
            if match:
                post["author_title"] = match.group(1).strip()

            # Post count
            match = re.search(r"Posts:\s*([\d,]+)", cell_text)
            post["post_count"] = match.group(1) if match else ""

            # Join date
            match = re.search(r"Join Date:\s*(\S+(?:\s+\S+)*?)(?:\s+Location:|\s+Posts:|\s+Reputation:|\s*$)", cell_text)
            post["join_date"] = match.group(1).strip() if match else ""

        # Post content (right column)
        content_cell = post_table.select_one("td.alt1")
        if content_cell:
            # Date: look for date pattern in the cell text (not always in .smallfont)
            cell_text = content_cell.get_text(" ", strip=True)
            date_match = re.search(
                r"(\d{1,2}(?:st|nd|rd|th)?\s+\w+\s+\d{4}[,\s]+\d{1,2}:\d{2}\s*[AP]M)",
                cell_text,
            )
            if date_match:
                post["date"] = date_match.group(1)

            # Content from div[id^="post_message_"]
            msg_div = content_cell.select_one("div[id^='post_message_']")
            if msg_div:
                post["content"] = msg_div.get_text("\n", strip=True)

        if post.get("content") or post.get("author"):
            posts.append(post)

    return {
        "title": title,
        "forum": forum,
        "posts": posts,
    }


def parse_search(html: str) -> list[dict]:
    """Parse search results page.

    Each dict: {id, title, forum, author, replies, views}
    """
    soup = BeautifulSoup(html, "lxml")
    results = []

    for link in soup.select("a[id^='thread_title_']"):
        thread_id = link["id"].replace("thread_title_", "")

        # Title: remove any <span class="highlight"> tags
        title = link.get_text(" ", strip=True)

        # Find the parent row for metadata
        row = link.find_parent("tr") or link.find_parent("td")
        forum = ""
        author = ""
        replies = 0
        views = 0

        if row:
            # Forum link
            forum_link = row.select_one("a[href$='/']")
            if forum_link:
                forum = forum_link.get_text(strip=True)

            # Author
            author_link = row.select_one("a[href*='members/']")
            if author_link:
                author = author_link.get_text(strip=True)

            # Stats from text
            stats = row.get_text()
            reply_match = re.search(r"Replies:\s*([\d,]+)", stats)
            if reply_match:
                replies = int(reply_match.group(1).replace(",", ""))
            view_match = re.search(r"Views:\s*([\d,]+)", stats)
            if view_match:
                views = int(view_match.group(1).replace(",", ""))

        results.append({
            "id": thread_id,
            "title": title,
            "forum": forum,
            "author": author,
            "replies": replies,
            "views": views,
        })

    return results

# uc-cli — unknowncheats.me in your terminal

Browse forums, threads, and search UnknownCheats from the command line.

## Install

```bash
pip install git+https://github.com/overtimepog/uc-cli.git
# or for dev:
git clone https://github.com/overtimepog/uc-cli.git
cd uc-cli && pip install -e .
```

Requires Python 3.9+.

## Usage

```bash
# List forums
uc forums

# List threads in a forum (by URL slug)
uc threads anti-cheat-bypass
uc threads counter-strike-2-a

# View a thread (by ID or URL)
uc thread 753248
uc thread https://www.unknowncheats.me/forum/anti-cheat-bypass/753248-steelseries-sonar.html

# Search
uc search "gpu spoof"
```

## How it works

Uses `cloudscraper` to bypass Cloudflare anti-bot protection, then parses HTML with BeautifulSoup + lxml. Falls back gracefully to plain `requests` if cloudscraper isn't installed.

## Dev

```bash
pip install -e ".[dev]"
pytest -v          # 15 tests, TDD-style with mock fixtures
```

## License

MIT

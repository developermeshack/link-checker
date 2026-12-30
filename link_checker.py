"""Link Checker: crawl one website and report links that don't work."""
import argparse
import csv
import sys
import time
from collections import deque
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser

AGENT = "link-checker/1.0"
MAX_BYTES = 2_000_000


class LinkParser(HTMLParser):
    """Collect the addresses in links and images."""

    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        wanted = {"a": "href", "img": "src"}.get(tag)
        for name, value in attrs:
            if name == wanted and value:
                self.links.append(value.strip())


def find_links(html, page_url):
    """Return the full web addresses in a page, without duplicates or #fragments."""
    parser = LinkParser()
    parser.feed(html)
    links = []
    for link in parser.links:
        try:
            url = urldefrag(urljoin(page_url, link)).url
            if urlsplit(url).scheme in ("http", "https") and url not in links:
                links.append(url)
        except ValueError:
            links.append(link)  # a malformed address: reported when it fails to open
    return links


def fetch(url, timeout=10):
    """Return (status, html, final address). Status is a number, or a short error message."""
    try:
        with urlopen(Request(url, headers={"User-Agent": AGENT}), timeout=timeout) as response:
            is_html = response.headers.get_content_type() == "text/html"
            charset = response.headers.get_content_charset() or "utf-8"
            raw = response.read(MAX_BYTES) if is_html else b""
            try:
                html = raw.decode(charset, errors="replace")
            except LookupError:
                html = raw.decode("utf-8", errors="replace")
            return response.status, html, response.url
    except HTTPError as error:
        return error.code, "", url
    except URLError as error:
        return f"failed: {error.reason}", "", url
    except (OSError, ValueError) as error:
        return f"failed: {error}", "", url


def robots_rules(start_url, get=fetch):
    rules = RobotFileParser()
    status, text, _ = get(urljoin(start_url, "/robots.txt"))
    rules.parse(text.splitlines() if status == 200 else [])
    return rules


def fetch_text(url, timeout=10):
    """Like fetch, but for robots.txt, which is plain text."""
    try:
        with urlopen(Request(url, headers={"User-Agent": AGENT}), timeout=timeout) as response:
            return response.status, response.read(MAX_BYTES).decode("utf-8", errors="replace"), url
    except HTTPError as error:
        return error.code, "", url
    except (OSError, ValueError) as error:
        return f"failed: {error}", "", url


def crawl(start_url, max_links=200, delay=0.5, get=fetch, allowed=lambda url: True):
    """Check links, following pages on the starting site only.

    Yields (address, status, page it was found on).
    """
    site = urlsplit(start_url).netloc
    queue = deque([(start_url, "")])
    seen = {start_url}
    checked = 0
    while queue and checked < max_links:
        url, found_on = queue.popleft()
        try:
            same_site = urlsplit(url).netloc == site
        except ValueError:
            same_site = False
        if same_site and not allowed(url):
            continue
        if checked and delay:
            time.sleep(delay)
        status, html, final_url = get(url)
        checked += 1
        yield url, status, found_on
        if same_site and urlsplit(final_url).netloc == site:
            for link in find_links(html, final_url):
                if link not in seen:
                    seen.add(link)
                    queue.append((link, url))


def is_broken(status):
    return not isinstance(status, int) or status >= 400


def main():
    parser = argparse.ArgumentParser(description="Find broken links on a website you look after.")
    parser.add_argument("url", help="address to start from, such as https://example.com")
    parser.add_argument("--max", type=int, default=200, help="most links to check (default 200)")
    parser.add_argument("--delay", type=float, default=0.5, help="seconds between requests (default 0.5)")
    parser.add_argument("--csv", metavar="FILE", help="save every result to a CSV file")
    args = parser.parse_args()
    if urlsplit(args.url).scheme not in ("http", "https"):
        parser.error("the address must start with http:// or https://")

    rules = robots_rules(args.url, fetch_text)
    results = []
    for url, status, found_on in crawl(
        args.url, args.max, max(args.delay, 0), allowed=lambda link: rules.can_fetch(AGENT, link)
    ):
        results.append((url, status, found_on))
        if is_broken(status):
            print(f"BROKEN  {status}  {url}\n        on {found_on or 'the starting address'}")

    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(["address", "status", "found on"])
            writer.writerows(results)

    broken = sum(is_broken(status) for _, status, _ in results)
    print(f"{len(results)} links checked, {broken} broken.")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())

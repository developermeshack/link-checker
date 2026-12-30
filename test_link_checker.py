import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from link_checker import AGENT, crawl, fetch, fetch_text, find_links, is_broken, robots_rules

PAGES = {
    "/": '<a href="/about#team">About</a> <a href="/missing">Old</a> <a href="/private">Private</a>',
    "/about": '<a href="/">Home</a> <img src="/logo.png">',
    "/private": "Hidden",
}


class Site(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/robots.txt":
            self.reply(200, "text/plain", "User-agent: *\nDisallow: /private")
        elif self.path in PAGES:
            self.reply(200, "text/html", PAGES[self.path])
        else:
            self.reply(404, "text/html", "Not found")

    def reply(self, status, kind, text):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(text.encode())

    def log_message(self, *args):
        pass


@pytest.fixture
def site():
    server = HTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def test_find_links_makes_full_addresses():
    html = '<a href="/a#x">1</a><a href="/a">2</a><a href="mailto:me@example.com">3</a><img src="b.png">'
    assert find_links(html, "https://example.com/docs/") == [
        "https://example.com/a", "https://example.com/docs/b.png",
    ]


def test_crawl_finds_broken_links_once(site):
    results = {url: (status, page) for url, status, page in crawl(site + "/", delay=0)}
    assert results[site + "/about"][0] == 200
    assert results[site + "/missing"] == (404, site + "/")
    assert results[site + "/logo.png"] == (404, site + "/about")
    assert len(results) == 5


def test_robots_rules_are_respected(site):
    rules = robots_rules(site, fetch_text)
    allowed = lambda url: rules.can_fetch(AGENT, url)
    assert site + "/private" not in [r[0] for r in crawl(site + "/", delay=0, allowed=allowed)]


def test_limit(site):
    assert len(list(crawl(site + "/", max_links=2, delay=0))) == 2


def test_other_sites_are_checked_but_not_followed():
    pages = {
        "https://a.test/": '<a href="https://b.test/">b</a>',
        "https://b.test/": '<a href="https://b.test/deep">deep</a>',
    }
    results = crawl("https://a.test/", delay=0, get=lambda url: (200, pages.get(url, ""), url))
    assert [r[0] for r in results] == ["https://a.test/", "https://b.test/"]


def test_failures_do_not_stop_the_crawl():
    status, _, _ = fetch("http://127.0.0.1:1/", timeout=1)
    assert is_broken(status)
    assert not is_broken(200)

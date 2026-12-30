# Link Checker

A command-line tool that crawls a website and lists the links and images that don't work, with the page each one is on.

**Built with:** Python only, no packages to install

## Use it

```
python3 link_checker.py https://example.com
python3 link_checker.py https://example.com --max 500 --csv results.csv
```

| Option | What it does |
|---|---|
| `--max` | Most links to check. Default 200 |
| `--delay` | Seconds to wait between requests. Default 0.5 |
| `--csv` | Save every result to a file |

It exits with code 1 when something is broken, so it can be used in an automated check.

## Good manners

It follows the site's `robots.txt`, waits between requests, and checks links to other sites without crawling them. Use it on sites you look after.

## Test it

```
pip install pytest
pytest
```

The tests run a small website on your own computer, so they don't need the internet.

**Limits:** it reads the HTML a server sends, so links added later by JavaScript are missed. Some sites block automated requests, and those links can show as broken when they work in a browser.

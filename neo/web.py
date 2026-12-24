"""Web search (SearXNG, then DuckDuckGo) and opening pages."""
import html, ipaddress, json, os, re, socket, urllib.parse, urllib.request

from .config import VERSION


SEARX = os.environ.get("SEARX_URL", "http://127.0.0.1:8888").rstrip("/")
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Neollama/" + VERSION}


def clean(markup):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", markup))).strip()


def parse_results(page, limit=5):
    """Read search results out of DuckDuckGo's plain HTML page."""
    out = []
    for block in page.split('class="result__a"')[1:limit + 1]:
        href = re.search(r'href="([^"]+)"', block)
        title = re.search(r">(.*?)</a>", block, re.S)
        snippet = re.search(r'result__snippet[^>]*>(.*?)</(?:a|td|div)>', block, re.S)
        if not (href and title):
            continue
        link = html.unescape(href.group(1))
        if link.startswith("//"):
            link = "https:" + link
        link = urllib.parse.parse_qs(urllib.parse.urlparse(link).query).get("uddg", [link])[0]
        out.append(f"{len(out) + 1}. {clean(title.group(1))}\n   {link}\n   "
                   f"{clean(snippet.group(1)) if snippet else ''}")
    return "\n".join(out)


def searx_search(query, limit=5):
    """Ask a SearXNG server (JSON API). Returns the formatted results, or "" if none."""
    url = SEARX + "/search?" + urllib.parse.urlencode({"q": query, "format": "json"})
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15) as res:
        data = json.load(res)
    out = []
    for r in data.get("results", [])[:limit]:
        out.append(f"{len(out) + 1}. {clean(r.get('title', ''))}\n   {r.get('url', '')}\n   "
                   f"{clean(r.get('content', ''))}")
    return "\n".join(out)


def web_search(query):
    searx_err = ""
    try:                                  # local SearXNG first, DuckDuckGo as a fallback
        found = searx_search(query)
        if found:
            return found
        searx_err = "SearXNG returned no results"
    except (OSError, ValueError) as e:    # not running, JSON disabled (403), bad reply
        searx_err = f"SearXNG at {SEARX} failed: {e}"
    try:
        return ddg_search(query)
    except RuntimeError as e:
        raise RuntimeError(f"{e}; {searx_err}")


def ddg_search(query):
    req = urllib.request.Request("https://html.duckduckgo.com/html/",
                                 urllib.parse.urlencode({"q": query}).encode(), UA)
    with urllib.request.urlopen(req, timeout=15) as res:
        status = res.status
        page = res.read().decode("utf-8", "replace")
    found = parse_results(page)
    if found:
        return found
    if status == 202 or re.search(r"anomaly|captcha|unusual traffic", page, re.I):
        raise RuntimeError("DuckDuckGo blocked the request (bot check)")
    raise RuntimeError(f"DuckDuckGo returned no readable results (HTTP {status}, "
                       f"{len(page)} bytes)")


def page_text(page, limit=2500):
    page = re.sub(r"(?is)<(script|style|nav|header|footer|svg|noscript)\b.*?</\1>", " ", page)
    return clean(page)[:limit] or "The page has no readable text."


def web_open(url):
    parts = urllib.parse.urlparse(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return "Not a web address."
    for info in socket.getaddrinfo(parts.hostname, parts.port or 80):
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local:
            return "Blocked: that address is on your own computer or network."
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15) as res:
        if "html" not in res.headers.get("Content-Type", "") and "text" not in res.headers.get("Content-Type", ""):
            return "The page is not text."
        return page_text(res.read(500_000).decode("utf-8", "replace"))

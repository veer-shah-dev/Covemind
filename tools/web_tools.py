"""
Covemind Web Tools
Provides internet research capabilities:
  - web_search         : DuckDuckGo search, returns top results
  - fetch_webpage      : Download and parse a webpage's main text
  - get_weather        : Current weather for a location (via wttr.in, no API key needed)
  - search_news        : Recent news headlines via DuckDuckGo news
"""

import json
import re
from datetime import datetime
from typing import Optional
from urllib.parse import urlencode, quote_plus

from core.logger import log, error_log

# ─── Optional Dependencies ───────────────────────────────────────────────────
try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False
    log.warning("requests not installed. Run: pip install requests")

try:
    from bs4 import BeautifulSoup
    HAS_BS4 = True
except ImportError:
    HAS_BS4 = False
    log.warning("beautifulsoup4 not installed. Run: pip install beautifulsoup4")

try:
    try:
        from ddgs import DDGS
    except ImportError:
        from duckduckgo_search import DDGS
    HAS_DDGS = True
except ImportError:
    HAS_DDGS = False
    log.warning("ddgs / duckduckgo-search not installed. Run: pip install ddgs")


# ─── Shared Session ──────────────────────────────────────────────────────────
_SESSION = None

def _get_session():
    global _SESSION
    if _SESSION is None and HAS_REQUESTS:
        _SESSION = requests.Session()
        _SESSION.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0 Safari/537.36"
            )
        })
    return _SESSION


# ─── Tools ───────────────────────────────────────────────────────────────────

def web_search(query: str, max_results: int = 5) -> str:
    """
    Search the web using DuckDuckGo and return the top results.
    No API key required.

    Args:
        query:       The search query string.
        max_results: Number of results to return (1–10).
    """
    if not HAS_DDGS:
        return "Error: duckduckgo-search is not installed. Run: pip install duckduckgo-search"

    log.info(f"Web search: {query}")
    try:
        # Search engines frequently block or change their pages, so try several backends,
        # then the news index, before giving up.
        results = []
        n = min(max_results, 10)
        for backend in ("auto", "duckduckgo", "bing", "brave", "mojeek", "yahoo"):
            try:
                results = list(DDGS().text(query, max_results=n, backend=backend))
            except Exception as be_err:
                log.debug(f"Web search backend {backend} failed: {be_err}")
                results = []
            if results:
                break
        if not results:
            try:
                results = [{"title": r.get("title"), "href": r.get("url"), "body": r.get("body")}
                           for r in DDGS().news(query, max_results=n)]
            except Exception:
                results = []

        if not results:
            return (f"Web search is unavailable right now (no search engine returned results for '{query}'). "
                    "Tell the user you could not search the web; do not answer from memory as if it were current.")

        lines = [f"Web Search Results for: '{query}'\n{'─'*50}"]
        for i, r in enumerate(results, 1):
            title = r.get("title", "No title")
            url   = r.get("href", "")
            body  = r.get("body", "")[:300]
            lines.append(f"\n[{i}] {title}\n    {url}\n    {body}")

        return "\n".join(lines)

    except Exception as e:
        error_log.error(f"Web search failed: {e}")
        return f"Web search failed: {str(e)}"


def _public_url_problem(url: str) -> Optional[str]:
    """
    Return why a URL may not be fetched, or None if it is a normal public http(s) address.
    Blocks this PC, the local network and cloud metadata addresses so a web page (or injected
    instructions) can't make Covemind poke at the router, Ollama, or its own API.
    """
    import ipaddress
    import socket
    from urllib.parse import urlsplit

    try:
        parts = urlsplit(url)
    except Exception:
        return "the address could not be read"
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return "only http and https web addresses can be opened"
    try:
        infos = socket.getaddrinfo(parts.hostname, parts.port or (443 if parts.scheme == "https" else 80))
    except socket.gaierror:
        return None  # unresolvable: let the request fail normally
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        # Only normal internet addresses: this excludes loopback, private LAN ranges, link-local
        # (cloud metadata), carrier-grade NAT (100.64/10, e.g. Tailscale) and reserved ranges.
        if not ip.is_global or ip.is_multicast:
            return "addresses on this computer or your local network are not allowed"
    return None


def safe_public_get(session, url: str, timeout: int = 15):
    """
    GET a public web page, refusing local/private addresses, including after redirects.
    Returns (response, error_message); exactly one of them is None.
    """
    from urllib.parse import urljoin

    problem = _public_url_problem(url)
    if problem:
        return None, f"That web address is not allowed ({problem})."
    current = url
    for _ in range(6):
        response = session.get(current, timeout=timeout, allow_redirects=False)
        if response.status_code in (301, 302, 303, 307, 308) and response.headers.get("location"):
            current = urljoin(current, response.headers["location"])
            problem = _public_url_problem(current)
            if problem:
                return None, f"The page redirected to an address that is not allowed ({problem})."
            continue
        return response, None
    return None, "The page redirected too many times."


def fetch_webpage(url: str, max_chars: int = 8_000) -> str:
    """
    Fetch a webpage and return its main text content, stripped of HTML.
    Useful for reading articles, documentation, and web pages.

    Args:
        url:       The URL to fetch.
        max_chars: Maximum characters of text to return.
    """
    if not HAS_REQUESTS:
        return "Error: requests is not installed. Run: pip install requests"

    log.info(f"Fetching webpage: {url}")
    try:
        session = _get_session()
        # Redirects are followed by hand so a public page can't bounce us to a local address.
        response, refused = safe_public_get(session, url, timeout=15)
        if refused:
            return f"Error: {refused}"
        response.raise_for_status()

        content_type = response.headers.get("content-type", "")
        if "text/html" not in content_type and "text/plain" not in content_type:
            return f"Warning: URL returned non-HTML content ({content_type}). Cannot parse."

        if HAS_BS4:
            soup = BeautifulSoup(response.text, "html.parser")
            # Remove script/style noise
            for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
                tag.decompose()
            text = soup.get_text(separator="\n", strip=True)
        else:
            # Crude fallback: strip HTML tags with regex
            text = re.sub(r"<[^>]+>", " ", response.text)
            text = re.sub(r"\s+", " ", text).strip()

        # Truncate
        if len(text) > max_chars:
            text = text[:max_chars] + f"\n\n[...truncated at {max_chars:,} chars]"

        return f"Content from {url}:\n{'─'*50}\n{text}"

    except requests.exceptions.Timeout:
        return f"Error: Request timed out fetching '{url}'."
    except requests.exceptions.HTTPError as e:
        return f"Error: HTTP {e.response.status_code} when fetching '{url}'."
    except Exception as e:
        error_log.error(f"fetch_webpage failed for {url}: {e}")
        return f"Error fetching webpage: {str(e)}"


def _saved_city() -> str:
    """The city from the set-up; without one the weather service guesses it from the internet connection."""
    from core.paths import user_preferences_file
    try:
        return str(json.loads(user_preferences_file().read_text(encoding="utf-8")).get("preferred_city") or "").strip()
    except (OSError, ValueError, AttributeError):
        return ""


def _forecast_text(data: dict, location: str) -> str:
    """wttr.in's JSON as a few plain lines: now, and rain chance and temperatures for three days."""
    now = data["current_condition"][0]
    place = location or data["nearest_area"][0]["areaName"][0]["value"]
    lines = [f"The current weather in {place}: {now['weatherDesc'][0]['value'].strip()}, {now['temp_C']}°C, feels like {now['FeelsLikeC']}°C"]
    try:
        seen = datetime.strptime(now["localObsDateTime"], "%Y-%m-%d %I:%M %p")
        hour = seen.hour if data["weather"][0].get("date", f"{seen:%Y-%m-%d}") == f"{seen:%Y-%m-%d}" else 0  # measured before midnight
    except (KeyError, ValueError):
        hour = 0
    for day, name in zip(data["weather"], ("Today", "Tomorrow", "Day after tomorrow")):
        # Each entry covers three hours ("1500" = 3 to 6 PM); this morning's rain says nothing about tonight.
        coming = [h for h in day["hourly"] if name != "Today" or int(h.get("time", 2100)) // 100 + 3 > hour]
        rain = max(int(h["chanceofrain"]) for h in coming or day["hourly"])
        lines.append(f"{name}: {day['mintempC']} to {day['maxtempC']}°C, chance of rain {rain}%")
    return "\n".join(lines)


def get_weather(location: str = "") -> str:
    """
    Get the weather now and the forecast for today, tomorrow and the day after (temperature, chance of rain).
    Uses the free wttr.in service — no API key required.

    Args:
        location: City name, coordinates, or airport code (e.g., 'London', 'New York', 'JFK'). If empty, uses the user's own city.
    """
    if not HAS_REQUESTS:
        return "Error: requests is not installed. Run: pip install requests"

    location = location.strip() or _saved_city()
    log.info(f"Fetching weather for: {location if location else 'current location'}")
    try:
        session = _get_session()
        try:
            forecast = session.get(f"https://wttr.in/{quote_plus(location)}?format=j1", timeout=10)
            forecast.raise_for_status()
            return _forecast_text(forecast.json(), location)
        except Exception as e:
            log.info(f"No forecast ({e}); asking for the current weather only.")

        # Use a custom format for voice-friendly text: Location: Condition, Temp, Feels like
        # %l = location, %C = condition, %t = temp, %f = feels like
        fmt = "%l:+%C,+%t,+feels+like+%f"
        
        if location:
            encoded = quote_plus(location)
            url = f"https://wttr.in/{encoded}?format={fmt}"
        else:
            url = f"https://wttr.in/?format={fmt}"
            
        # Override the browser User-Agent to force plain text instead of HTML
        response = session.get(url, headers={"User-Agent": "curl/7.68.0"}, timeout=10)
        response.raise_for_status()
        
        weather_text = response.text.strip()
        if not weather_text or "<html" in weather_text.lower():
            return f"Could not retrieve weather for '{location}'."
        
        return f"The current weather in {weather_text}"

    except Exception as e:
        error_log.error(f"Weather fetch failed for {location}: {e}")
        return f"Error fetching weather: {str(e)}"


def search_news(query: str, max_results: int = 5) -> str:
    """
    Search for recent news articles using DuckDuckGo News.

    Args:
        query:       Topic or keywords to search news for.
        max_results: Number of headlines to return (1–10).
    """
    if not HAS_DDGS:
        return "Error: duckduckgo-search is not installed. Run: pip install duckduckgo-search"

    log.info(f"News search: {query}")
    try:
        results = list(DDGS().news(query, max_results=min(max_results, 10)))

        if not results:
            return f"No news found for: '{query}'"

        lines = [f"News Results for: '{query}'\n{'─'*50}"]
        for i, r in enumerate(results, 1):
            title  = r.get("title", "No title")
            url    = r.get("url", "")
            source = r.get("source", "Unknown source")
            date   = r.get("date", "")
            body   = r.get("body", "")[:200]
            lines.append(f"\n[{i}] {title}\n    Source: {source} | {date}\n    {url}\n    {body}")

        return "\n".join(lines)

    except Exception as e:
        error_log.error(f"News search failed: {e}")
        return f"News search failed: {str(e)}"

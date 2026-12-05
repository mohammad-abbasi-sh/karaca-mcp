"""HTTP layer for karaca_mcp — Karaca (www.karaca.com), Türkiye's
household-name homeware retailer (cookware, tableware, small
appliances, home textiles; founded 1973, 170 stores in 55 provinces).

All data is server-rendered HTML — no login, no API key (verified
live 2026-12-05):

- Search:  GET /product/search?q=<query>&page=<n>&sort=<sort> —
  schema.org ItemList JSON-LD (40 products/page, name, URL, image,
  offers.price in TRY, availability, aggregateRating) + "(N ürün)"
  total text. No-match queries return HTTP 200 with 40 fallback
  products and an "ürün bulunamadı" notice (exact_match=false).
- Product detail: GET /urun/<slug> — schema.org Product JSON-LD
  (name, description, sku, gtin, brand, offers price/availability,
  aggregateRating, review list) + BreadcrumbList (category path) +
  FAQPage (product Q&A).
- Category listings: GET /<category-slug>?page=<n>&sort=<sort> — same
  ItemList JSON-LD shape as search (40/page).
- Categories: the homepage mega-menu
  (chrome-mega-menu__category-item links: 6 departments).
- Stores: GET /magazalarimiz — 170 stores embedded as JSON in hidden
  divs (name, address, phone, city, state, lat/lng, working hours).
- Sort ids (verified live; ?sort=<id> re-renders server-side):
  price_asc, price_desc, sales_avg, total_wishlist,
  discount_rate.store_2, total_review.store_2, date_available.

Transport: the site answers plain HTTP 200 with a browser User-Agent
(no bot wall — verified live 2026-12-05), so this is plain httpx with
a browser UA + Referer, one request at a time (~1s apart), read-only,
2 attempts on 5xx/network errors. TLS: the egress proxy MITMs with
its own CA, which lives in the system bundle but NOT in httpx's
bundled certifi store — same beyazperde CA-bundle pattern as the
other factory servers.
"""
from __future__ import annotations

import os
import re
import time
from urllib.parse import quote

import httpx

SITE_BASE = "https://www.karaca.com"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
TIMEOUT = 30.0
MIN_INTERVAL = 1.0  # seconds between requests — be polite
_last_fetch = 0.0

_HEADERS = {
    "User-Agent": UA,
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Referer": SITE_BASE + "/",
}

_SEGMENT = re.compile(r"^[\w\-\.]+$", re.UNICODE)

# Sort ids the site's own PLP offers (verified live 2026-12-05).
SORTS = {
    "price_asc": "En Düşük Fiyat",
    "price_desc": "En Yüksek Fiyat",
    "sales_avg": "En Çok Satan",
    "total_wishlist": "En Çok Beğenilen",
    "discount_rate.store_2": "En Yüksek İndirim Oranı",
    "total_review.store_2": "En Çok Değerlendirilenler",
    "date_available": "En Yeniler",
}


class KaracaError(RuntimeError):
    pass


# TLS trust: the egress proxy MITMs with its own CA, which lives in
# the system bundle (/etc/ssl/certs/ca-certificates.crt) but NOT in
# httpx's bundled certifi store — certifi-only verification fails
# with CERTIFICATE_VERIFY_FAILED from this VM. Prefer an explicit
# CA-bundle env var, then the system bundle, then certifi default.
_VERIFY: str | bool = (
    os.environ.get("SSL_CERT_FILE")
    or os.environ.get("CURL_CA_BUNDLE")
    or os.environ.get("REQUESTS_CA_BUNDLE")
    or (
        "/etc/ssl/certs/ca-certificates.crt"
        if os.path.exists("/etc/ssl/certs/ca-certificates.crt")
        else True
    )
)


def _client() -> httpx.Client:
    # NOTE: we read the proxy URL from the environment but never log it.
    # trust_env=False because httpx fails to parse bracketed IPv6 entries
    # (e.g. [::1]) that some environments put in no_proxy.
    proxy = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")
    return httpx.Client(
        headers=_HEADERS,
        timeout=TIMEOUT,
        proxy=proxy or None,
        trust_env=False,
        follow_redirects=True,
        verify=_VERIFY,
    )


def _get_text(url: str) -> str:
    global _last_fetch
    last_exc: Exception | None = None
    r: httpx.Response | None = None
    for attempt in range(2):
        wait = MIN_INTERVAL - (time.monotonic() - _last_fetch)
        if wait > 0:
            time.sleep(wait)
        try:
            with _client() as c:
                r = c.get(url)
            _last_fetch = time.monotonic()
        except httpx.HTTPError as e:
            last_exc = e
            if attempt == 0:
                time.sleep(1.0)
                continue
            raise KaracaError(f"network error fetching {url}: {e}") from e
        if r.status_code in (429, 500, 502, 503):
            if attempt == 0:
                time.sleep(1.0)
                continue
        break
    assert r is not None  # loop always assigns r or raises
    if r.status_code == 404:
        raise KaracaError(f"not found (HTTP 404): {url}")
    if r.status_code == 403:
        raise KaracaError(
            f"blocked by the site (HTTP 403) — bot wall; try again later: {url}"
        )
    if r.status_code == 429:
        raise KaracaError(
            f"rate-limited by the site (HTTP 429) — try again later: {url}"
        )
    if r.status_code != 200:
        raise KaracaError(f"unexpected HTTP {r.status_code} for {url}")
    r.encoding = "utf-8"
    return r.text


def _validate_sort(sort: str | None) -> str | None:
    if not sort:
        return None
    sort = sort.strip()
    if sort not in SORTS:
        raise ValueError(
            f"unknown sort {sort!r}; valid sorts: {', '.join(SORTS)}"
        )
    return sort


def _validate_segment(value: str, what: str) -> str:
    value = (value or "").strip()
    if not value:
        raise ValueError(f"{what} must not be empty")
    if value.startswith("http"):
        if "karaca.com" not in value:
            raise ValueError(f"not a karaca.com URL: {value!r}")
        value = re.sub(r"^https?://www\.karaca\.com", "", value)
    value = value.strip("/").split("#")[0].split("?")[0]
    if not value or "/" in value or not _SEGMENT.match(value):
        raise ValueError(f"not a Karaca {what} slug: {value!r}")
    return value


def fetch_search(query: str, page: int = 1, sort: str | None = None) -> str:
    """One search-results page (40 products).

    query: free text, e.g. "tencere". page: 1-based (?page=N).
    sort: one of SORTS (server-side, verified live).
    """
    query = (query or "").strip()
    if not query:
        raise ValueError("search query must not be empty")
    sort = _validate_sort(sort)
    url = f"{SITE_BASE}/product/search?q={quote(query)}"
    if page and page > 1:
        url += f"&page={int(page)}"
    if sort:
        url += f"&sort={quote(sort)}"
    return _get_text(url)


def fetch_product(product: str) -> str:
    """One product-detail page.

    product: a slug such as "karaca-hatir-perfetto-espresso-ve-turk-kahve-makinesi-inox",
    a path such as "/urun/<slug>", or a full karaca.com /urun/ URL.
    """
    value = (product or "").strip()
    if not value:
        raise ValueError("product must not be empty")
    if value.startswith("http"):
        if "karaca.com" not in value:
            raise ValueError(f"not a karaca.com URL: {value!r}")
        value = re.sub(r"^https?://www\.karaca\.com", "", value)
    value = value.strip("/").split("#")[0].split("?")[0]
    if value.startswith("urun/"):
        value = value[5:]
    slug = _validate_segment(value, "product")
    return _get_text(f"{SITE_BASE}/urun/{quote(slug)}")


def fetch_category(category: str, page: int = 1, sort: str | None = None) -> str:
    """One category-listing page (40 products).

    category: a slug such as "6-kisilik-yemek-takimi" or "mutfak-grubu",
    a path such as "/<slug>", or a full karaca.com URL. page: 1-based.
    sort: one of SORTS (server-side, verified live).
    """
    slug = _validate_segment(category, "category")
    sort = _validate_sort(sort)
    url = f"{SITE_BASE}/{quote(slug)}"
    params = []
    if page and page > 1:
        params.append(f"page={int(page)}")
    if sort:
        params.append(f"sort={quote(sort)}")
    if params:
        url += "?" + "&".join(params)
    return _get_text(url)


def fetch_home() -> str:
    """The homepage (department mega-menu navigation)."""
    return _get_text(SITE_BASE + "/")


def fetch_stores() -> str:
    """The stores page (/magazalarimiz — 170 stores as embedded JSON)."""
    return _get_text(SITE_BASE + "/magazalarimiz")


def health_check() -> dict:
    """One polite probe: homepage + one search page.

    Returns {"status": "ok"|"blocked"|"error", "http_status": ...,
    "url": ...}. No product detail is fetched.
    """
    try:
        home = fetch_home()
        if "karaca" not in home.lower():
            return {"status": "error", "http_status": 200,
                    "url": SITE_BASE + "/",
                    "detail": "unexpected homepage content"}
        search = fetch_search("tencere")
        if "application/ld+json" not in search:
            return {"status": "error", "http_status": 200,
                    "url": SITE_BASE + "/product/search?q=tencere",
                    "detail": "search page has no product data"}
        return {"status": "ok", "http_status": 200, "url": SITE_BASE + "/"}
    except KaracaError as e:
        msg = str(e)
        status = "blocked" if ("403" in msg or "429" in msg) else "error"
        code = 403 if "403" in msg else (429 if "429" in msg else None)
        return {"status": status, "http_status": code,
                "url": SITE_BASE + "/", "detail": msg}

"""Parsing for karaca_mcp — stdlib only (re, json, html).

Data sources (all server-rendered, verified live 2026-12-05):
- Listings (search + category): schema.org ItemList JSON-LD, 40 items
  per page; total from the "(N ürün)" text next to the heading.
  A no-match search still returns HTTP 200 with 40 fallback
  (bestseller) products and no server-rendered "no results" notice,
  so exact_match is decided by name check (see parse_listing).
- Product detail: schema.org Product JSON-LD (price, availability,
  rating, reviews) + BreadcrumbList (category path) + FAQPage.
- Homepage: mega-menu category items
  (chrome-mega-menu__category-item) = 6 departments, plus the top-nav
  special collections (Çeyiz Seti, İndirimli Ürünler, Çok Satan,
  Markalar, Kampanyalar).
- Stores (/magazalarimiz): 170 stores as JSON blobs inside hidden
  divs (class store-find-change-map<id>).
"""
from __future__ import annotations

import html as _html
import json
import math
import re

_LD_RE = re.compile(
    r'<script type="application/ld\+json">(.*?)</script>', re.S
)
_TOTAL_RE = re.compile(r"\(([\d\.]+)\s*ürün\)")
_NAV_ITEM_RE = re.compile(
    r'href="(/[^"]+)" class="chrome-mega-menu__category-item[^"]*">([^<]+)<'
)
_NAV_SPECIAL_RE = re.compile(
    r'<a class="chrome-desktop__nav-item" href="(/[^"]+)">([^<]+)</a>'
)
_STORE_DIV_RE = re.compile(
    r'<div[^>]*class="store-find-change-map\d+"[^>]*>', re.S
)
# The store JSON's "mail" field embeds raw unescaped HTML
# (<a href="/cdn-cgi/l/email-protection" ...>), which breaks json.loads
# — strip it before parsing (the value is a Cloudflare-protected
# public contact email; phone + address are kept instead).
_STORE_MAIL_RE = re.compile(r'"mail":"<a.*?</a>",', re.S)

_TR_FOLD_MAP = str.maketrans({
    "İ": "i", "I": "i", "ı": "i", "Ş": "s", "ş": "s",
    "Ğ": "g", "ğ": "g", "Ü": "u", "ü": "u", "Ö": "o", "ö": "o",
    "Ç": "c", "ç": "c",
})


def tr_fold(s: str) -> str:
    """Fold Turkish text for loose matching (istanbul == İstanbul)."""
    s = (s or "").casefold()
    # casefold turns İ into i + combining dot above; drop the dot.
    s = s.replace("i̇", "i")
    return s.translate(_TR_FOLD_MAP)


def _json_ld_blocks(html_text: str) -> list[dict]:
    out: list[dict] = []
    for m in _LD_RE.finditer(html_text):
        try:
            data = json.loads(m.group(1))
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(data, dict):
            out.append(data)
        elif isinstance(data, list):
            out.extend(d for d in data if isinstance(d, dict))
    return out


def _find_ld(html_text: str, wanted: str) -> dict | None:
    for block in _json_ld_blocks(html_text):
        if block.get("@type") == wanted:
            return block
    return None


def _clean(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", _html.unescape(str(text))).strip()


def _price(value) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _in_stock(offers: dict | None) -> bool | None:
    if not offers:
        return None
    avail = str(offers.get("availability", ""))
    if "InStock" in avail:
        return True
    if "OutOfStock" in avail:
        return False
    return None


def _slug_from_url(url: str) -> str:
    url = (url or "").strip().rstrip("/")
    return url.rsplit("/", 1)[-1]


def _rating(item: dict) -> tuple[float | None, int | None]:
    agg = item.get("aggregateRating") or {}
    rating = _price(agg.get("ratingValue"))
    count = agg.get("reviewCount")
    try:
        count = int(count) if count is not None else None
    except (TypeError, ValueError):
        count = None
    return rating, count


def parse_listing(html_text: str, query: str | None = None) -> dict:
    """Parse a search- or category-listing page.

    Returns {"total": int|None, "exact_match": bool,
    "items": [{name, slug, url, price_try, in_stock, rating,
    review_count, image}]}.

    exact_match: a no-match search returns HTTP 200 with fallback
    (bestseller) products and no server-rendered "no results" notice,
    so for searches it is decided by name check (same approach as
    defacto-mcp): True when the query (or one of its tokens, len>=3)
    appears in at least one returned product name. Category pages
    (query=None) always report True.
    """
    total = None
    m = _TOTAL_RE.search(html_text)
    if m:
        try:
            total = int(m.group(1).replace(".", ""))
        except ValueError:
            total = None
    items: list[dict] = []
    item_list = _find_ld(html_text, "ItemList")
    if item_list:
        for el in item_list.get("itemListElement", []) or []:
            item = el.get("item") or {}
            if not isinstance(item, dict):
                continue
            offers = item.get("offers") or {}
            rating, review_count = _rating(item)
            name = _clean(item.get("name"))
            url = str(item.get("url") or "")
            if not name or not url:
                continue
            items.append({
                "name": name,
                "slug": _slug_from_url(url),
                "url": url,
                "price_try": _price(offers.get("price")),
                "in_stock": _in_stock(offers),
                "rating": rating,
                "review_count": review_count,
                "image": str(item.get("image") or ""),
            })
    exact_match = True
    if query:
        folded_q = tr_fold(query)
        tokens = [t for t in folded_q.split() if len(t) >= 3]
        names = " ".join(tr_fold(i["name"]) for i in items)
        exact_match = bool(
            (folded_q and folded_q in names)
            or any(t in names for t in tokens)
        )
    return {"total": total, "exact_match": exact_match, "items": items}


def parse_product(html_text: str) -> dict:
    """Parse a product-detail page.

    Returns {"name", "slug", "url", "description", "sku", "brand",
    "price_try", "in_stock", "rating", "review_count", "reviews":
    [{author, date, body}], "categories": [names], "image",
    "faq": [{question, answer}]}.
    """
    product = _find_ld(html_text, "Product") or {}
    offers = product.get("offers") or {}
    rating, review_count = _rating(product)
    reviews: list[dict] = []
    for r in (product.get("review") or [])[:3]:
        if not isinstance(r, dict):
            continue
        author = r.get("author") or {}
        reviews.append({
            "author": _clean(author.get("name")) if isinstance(author, dict) else "",
            "date": str(r.get("datePublished") or ""),
            "body": _clean(r.get("reviewBody"))[:600],
        })
    categories: list[str] = []
    crumbs = _find_ld(html_text, "BreadcrumbList") or {}
    for el in crumbs.get("itemListElement", []) or []:
        name = _clean(el.get("name"))
        if name and name != "Ana Sayfa":
            categories.append(name)
    # Last crumb is the product itself — drop it.
    if categories and product.get("name") and categories[-1] == _clean(product.get("name")):
        categories = categories[:-1]
    faq: list[dict] = []
    faq_page = _find_ld(html_text, "FAQPage") or {}
    for q in (faq_page.get("mainEntity") or [])[:5]:
        if not isinstance(q, dict):
            continue
        ans = q.get("acceptedAnswer") or {}
        faq.append({
            "question": _clean(q.get("name")),
            "answer": _clean(ans.get("text"))[:500],
        })
    url = str(offers.get("url") or product.get("url") or "")
    return {
        "name": _clean(product.get("name")),
        "slug": _slug_from_url(url),
        "url": url,
        "description": _clean(product.get("description")),
        "sku": str(product.get("sku") or ""),
        "brand": _clean((product.get("brand") or {}).get("name"))
        if isinstance(product.get("brand"), dict) else "",
        "price_try": _price(offers.get("price")),
        "in_stock": _in_stock(offers),
        "rating": rating,
        "review_count": review_count,
        "reviews": reviews,
        "categories": categories,
        "image": str(product.get("image") or ""),
        "faq": faq,
    }


def parse_categories(html_text: str) -> dict:
    """Parse the homepage navigation.

    Returns {"departments": [{name, slug, url}], "collections":
    [{name, slug, url}]} — 6 departments from the mega-menu plus the
    top-nav special collections.
    """
    departments: list[dict] = []
    seen: set[str] = set()
    for href, name in _NAV_ITEM_RE.findall(html_text):
        slug = href.strip("/")
        if slug in seen:
            continue
        seen.add(slug)
        departments.append({
            "name": _clean(name), "slug": slug,
            "url": "https://www.karaca.com" + href,
        })
    collections: list[dict] = []
    for href, name in _NAV_SPECIAL_RE.findall(html_text):
        slug = href.strip("/")
        if slug in seen:
            continue
        seen.add(slug)
        collections.append({
            "name": _clean(name), "slug": slug,
            "url": "https://www.karaca.com" + href,
        })
    return {"departments": departments, "collections": collections}


def _extract_json_object(text: str, start: int) -> tuple[dict | None, int]:
    """Extract the JSON object starting at text[start] == '{', honouring
    strings. Returns (obj_or_None, end_index)."""
    depth = 0
    in_str = False
    esc = False
    i = start
    while i < len(text):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    raw = text[start:i + 1]
                    try:
                        return json.loads(raw), i + 1
                    except json.JSONDecodeError:
                        try:
                            return json.loads(_STORE_MAIL_RE.sub("", raw)), i + 1
                        except json.JSONDecodeError:
                            return None, i + 1
        i += 1
    return None, len(text)


def parse_stores(html_text: str) -> list[dict]:
    """Parse /magazalarimiz — 170 stores as JSON in hidden divs."""
    stores: list[dict] = []
    for m in _STORE_DIV_RE.finditer(html_text):
        brace = html_text.find("{", m.end())
        if brace < 0:
            continue
        obj, _ = _extract_json_object(html_text, brace)
        if not isinstance(obj, dict) or not obj.get("name"):
            continue
        stores.append({
            "id": obj.get("store_id"),
            "name": _clean(obj.get("name")),
            "type": _clean(obj.get("store_type")),
            "address": _clean(obj.get("address")),
            "phone": _clean(obj.get("phone")),
            "city": _clean(obj.get("city")),
            "district": _clean(obj.get("state")),
            "latitude": _price(obj.get("lat")),
            "longitude": _price(obj.get("lng")),
            "working_hours": _clean(obj.get("working_hours_text")),
            "url": "https://www.karaca.com/magazalarimiz/" + str(obj.get("url") or ""),
        })
    return stores


def total_pages(total: int | None, per_page: int = 40) -> int | None:
    if total is None:
        return None
    return max(1, math.ceil(total / per_page))

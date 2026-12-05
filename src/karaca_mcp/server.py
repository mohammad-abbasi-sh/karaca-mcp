"""MCP server: unofficial read-only access to Karaca (www.karaca.com)
— Türkiye's household-name homeware retailer: cookware, tableware,
small appliances, home textiles. Product search with TRY prices,
full product detail (price, rating, reviews, FAQ), category
listings, the department directory and all 170 stores."""
from __future__ import annotations

import json
import statistics
from datetime import datetime, timezone

from mcp.server.fastmcp import FastMCP

from . import http as _http
from . import parse as _P

mcp = FastMCP("karaca-mcp")

INSTRUCTIONS = """\
Unofficial read-only MCP server for Karaca (www.karaca.com) —
Türkiye's household-name homeware retailer (cookware, tableware,
small appliances, home textiles; founded 1973, 170 stores in 55
provinces): product search (karaca_search_products), full product
detail (karaca_get_product), category listings
(karaca_category_products), the department directory
(karaca_list_categories), price statistics over search results
(karaca_price_stats) and the store directory (karaca_list_stores).
Data comes from the site's own server-rendered pages: listings carry
schema.org ItemList JSON-LD (40 products/page: name, TRY price,
availability, rating, review count) and detail pages carry Product
JSON-LD (description, sku, brand, price, rating, reviews) plus a
BreadcrumbList category path and an FAQPage. Sorts are server-side
(price_asc, price_desc, sales_avg, total_wishlist,
discount_rate.store_2, total_review.store_2, date_available).
Honest limits, all verified live 2026-12-05: a search with no matches
returns HTTP 200 with 40 fallback products — the tools report
exact_match=false in that case, so check the flag before trusting a
result list; prices are the current list prices from the site's
JSON-LD (no discount history, no per-variant prices); review text is
limited to the first 3 reviews on the detail page; store hours are
the Mon–Sun range the site publishes. Listings show 40 items per
page. No login, no API key. Read-only; requests are spaced ~1s apart.
Built by Mohammad Abbasi (mohammad-abbasi-sh) —
https://almanibama.ir · https://mabbasi.ir — Turkey MCP factory.
"""

_SOURCE = "www.karaca.com"
_DISCLAIMER = (
    "Unofficial read-only Karaca data from the site's public pages; "
    "prices and availability change — verify on the official site "
    "before buying."
)
_PAGE_SIZE = 40
_MAX_PAGES = 3  # never fetch more than 3 listing pages (120 items) per call
_SORTS = _http.SORTS


def _envelope() -> dict:
    return {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": _SOURCE,
        "disclaimer": _DISCLAIMER,
    }


def _ok(payload: dict) -> str:
    return json.dumps({**_envelope(), **payload}, ensure_ascii=False)


def _err(e: Exception) -> str:
    return _ok({"error": str(e)})


def _limit(limit: int) -> int:
    try:
        limit = int(limit)
    except (TypeError, ValueError):
        limit = 10
    return max(1, min(limit, _PAGE_SIZE))


def _page(page: int) -> int:
    try:
        page = int(page)
    except (TypeError, ValueError):
        page = 1
    return max(1, page)


def _collect_listing(fetcher, first_page: int, limit: int,
                     query: str | None = None) -> dict:
    """Fetch listing pages until `limit` items or the end (max 3 pages)."""
    items: list[dict] = []
    total = None
    exact_match = True
    pages_fetched = 0
    page = first_page
    while len(items) < limit and pages_fetched < _MAX_PAGES:
        parsed = _P.parse_listing(fetcher(page), query=query)
        pages_fetched += 1
        if total is None:
            total = parsed["total"]
        exact_match = parsed["exact_match"]
        items.extend(parsed["items"])
        if len(parsed["items"]) < _PAGE_SIZE:
            break
        page += 1
    return {
        "total": total,
        "total_pages": _P.total_pages(total),
        "exact_match": exact_match,
        "items": items[:limit],
        "count": min(len(items), limit),
    }


@mcp.tool()
def karaca_search_products(
    query: str, limit: int = 10, page: int = 1, sort: str | None = None
) -> str:
    """Search Karaca products by keyword (e.g. "tencere", "yemek takımı",
    "kahve makinesi"). Returns up to `limit` products (max 40) with
    name, TRY price, stock, rating and review count, plus the total
    result count and total pages (40 per page). `sort` is one of:
    price_asc, price_desc, sales_avg, total_wishlist,
    discount_rate.store_2, total_review.store_2, date_available.
    Check `exact_match`: a query with no matches returns fallback
    products with exact_match=false."""
    try:
        limit = _limit(limit)
        page = _page(page)
        if sort is not None:
            _http._validate_sort(sort)
        res = _collect_listing(
            lambda p: _http.fetch_search(query, page=p, sort=sort),
            page, limit, query=query,
        )
        return _ok({
            "query": query, "page": page, "sort": sort,
            "total": res["total"], "total_pages": res["total_pages"],
            "exact_match": res["exact_match"],
            "count": res["count"], "products": res["items"],
        })
    except Exception as e:  # noqa: BLE001 — surfaced as tool JSON
        return _err(e)


@mcp.tool()
def karaca_get_product(product: str) -> str:
    """Full detail for one Karaca product: name, description, brand,
    sku, TRY price, stock, rating + review count, the first 3 customer
    reviews, the category path and product Q&A. `product` is a slug
    (e.g. "karaca-hatir-perfetto-espresso-ve-turk-kahve-makinesi-inox"),
    a path ("/urun/<slug>") or a full karaca.com /urun/ URL."""
    try:
        parsed = _P.parse_product(_http.fetch_product(product))
        if not parsed["name"]:
            return _ok({"error": f"no product data found for {product!r}",
                        "product": product})
        return _ok({"product": parsed})
    except Exception as e:  # noqa: BLE001 — surfaced as tool JSON
        return _err(e)


@mcp.tool()
def karaca_category_products(
    category: str, limit: int = 10, page: int = 1, sort: str | None = None
) -> str:
    """List products in one Karaca category (e.g. "6-kisilik-yemek-takimi",
    "mutfak-grubu", "kahve-makineleri" — see karaca_list_categories for
    departments). Returns up to `limit` products (max 40) with name, TRY
    price, stock, rating and review count, plus total and total pages.
    `sort` is one of: price_asc, price_desc, sales_avg, total_wishlist,
    discount_rate.store_2, total_review.store_2, date_available."""
    try:
        limit = _limit(limit)
        page = _page(page)
        if sort is not None:
            _http._validate_sort(sort)
        res = _collect_listing(
            lambda p: _http.fetch_category(category, page=p, sort=sort),
            page, limit,
        )
        return _ok({
            "category": category, "page": page, "sort": sort,
            "total": res["total"], "total_pages": res["total_pages"],
            "count": res["count"], "products": res["items"],
        })
    except Exception as e:  # noqa: BLE001 — surfaced as tool JSON
        return _err(e)


@mcp.tool()
def karaca_list_categories() -> str:
    """Karaca's department directory from the homepage navigation: 6
    departments (Sofra, Mutfak, Küçük Ev Aletleri, Ev ve Yaşam, Hobi
    Eğlence, Hediye) plus the special collections (Çeyiz Seti,
    İndirimli Ürünler, Çok Satan, Markalar, Kampanyalar). Each entry
    has a name, slug and URL; slugs feed karaca_category_products."""
    try:
        parsed = _P.parse_categories(_http.fetch_home())
        return _ok({
            "departments": parsed["departments"],
            "collections": parsed["collections"],
            "count": len(parsed["departments"]) + len(parsed["collections"]),
        })
    except Exception as e:  # noqa: BLE001 — surfaced as tool JSON
        return _err(e)


@mcp.tool()
def karaca_price_stats(
    query: str | None = None, category: str | None = None, pages: int = 2
) -> str:
    """Price statistics for a search query OR a category (give exactly
    one): min / median / mean / max TRY price, in-stock share and item
    count over up to `pages` listing pages (40 items each, max 3).
    Useful for "what does a tencere set cost at Karaca?" questions."""
    try:
        if bool(query) == bool(category):
            raise ValueError("give exactly one of query or category")
        try:
            pages = int(pages)
        except (TypeError, ValueError):
            pages = 2
        pages = max(1, min(pages, _MAX_PAGES))
        prices: list[float] = []
        in_stock = 0
        total = None
        exact_match = True
        fetched = 0
        for p in range(1, pages + 1):
            if query is not None:
                parsed = _P.parse_listing(
                    _http.fetch_search(query, page=p), query=query
                )
            else:
                assert category is not None
                parsed = _P.parse_listing(_http.fetch_category(category, page=p))
            fetched += 1
            if total is None:
                total = parsed["total"]
            exact_match = parsed["exact_match"]
            for item in parsed["items"]:
                if item["price_try"] is not None:
                    prices.append(item["price_try"])
                if item["in_stock"]:
                    in_stock += 1
            if len(parsed["items"]) < _PAGE_SIZE:
                break
        if not prices:
            return _ok({
                "query": query, "category": category,
                "total": total, "exact_match": exact_match,
                "count": 0, "error": "no priced products found",
            })
        prices.sort()
        return _ok({
            "query": query, "category": category,
            "total": total, "exact_match": exact_match,
            "count": len(prices), "pages_fetched": fetched,
            "min_try": prices[0], "median_try": statistics.median(prices),
            "mean_try": round(statistics.mean(prices), 2),
            "max_try": prices[-1],
            "in_stock": in_stock,
        })
    except Exception as e:  # noqa: BLE001 — surfaced as tool JSON
        return _err(e)


@mcp.tool()
def karaca_list_stores(city: str | None = None) -> str:
    """All 170 Karaca stores (55 provinces) with name, address, phone,
    district, coordinates and working hours. Filter by city name
    (e.g. "İstanbul", "Ankara", "İzmir" — Turkish-insensitive match);
    without a city, all stores are returned."""
    try:
        stores = _P.parse_stores(_http.fetch_stores())
        if city:
            want = _P.tr_fold(city)
            stores = [s for s in stores if _P.tr_fold(s["city"]) == want]
        return _ok({
            "city": city, "count": len(stores), "stores": stores,
        })
    except Exception as e:  # noqa: BLE001 — surfaced as tool JSON
        return _err(e)


@mcp.tool()
def karaca_health() -> str:
    """Health probe: homepage + one search page. Returns
    {"status": "ok"|"blocked"|"error", ...}."""
    try:
        return _ok(_http.health_check())
    except Exception as e:  # noqa: BLE001 — surfaced as tool JSON
        return _err(e)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()

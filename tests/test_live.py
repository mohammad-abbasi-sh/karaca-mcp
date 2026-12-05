"""Live tests for karaca_mcp — hit the real site (read-only, polite).

Run with:  python -m pytest tests/test_live.py -v
Skipped automatically when the site is unreachable (network error),
so CI stays green on transport failures; failures on real HTTP 200
responses are real failures.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest  # noqa: E402

from karaca_mcp import http as H  # noqa: E402
from karaca_mcp import parse as P  # noqa: E402
from karaca_mcp.server import (  # noqa: E402
    karaca_category_products,
    karaca_get_product,
    karaca_health,
    karaca_list_categories,
    karaca_list_stores,
    karaca_price_stats,
    karaca_search_products,
)


def _call(fn, *args, **kwargs):
    try:
        return json.loads(fn(*args, **kwargs))
    except H.KaracaError as e:
        pytest.skip(f"site unreachable: {e}")


def test_live_search_tencere():
    res = _call(karaca_search_products, "tencere", limit=5)
    assert "error" not in res, res.get("error")
    assert res["exact_match"] is True
    assert res["total"] and res["total"] > 100
    assert res["total_pages"] and res["total_pages"] > 1
    assert res["count"] == 5
    assert all("tencere" in P.tr_fold(p["name"]) for p in res["products"])
    assert all(p["price_try"] and p["price_try"] > 0 for p in res["products"])


def test_live_search_sorted_price_asc():
    res = _call(
        karaca_search_products, "tencere", limit=5, sort="price_asc"
    )
    assert "error" not in res, res.get("error")
    prices = [p["price_try"] for p in res["products"]]
    assert prices == sorted(prices), prices


def test_live_search_no_match():
    res = _call(karaca_search_products, "xyzqqqnonexistent", limit=5)
    assert "error" not in res, res.get("error")
    assert res["exact_match"] is False


def test_live_get_product():
    res = _call(
        karaca_get_product,
        "karaca-hatir-perfetto-espresso-ve-turk-kahve-makinesi-inox",
    )
    assert "error" not in res, res.get("error")
    p = res["product"]
    assert p["name"].startswith("Karaca Hatır Perfetto")
    assert p["price_try"] and p["price_try"] > 0
    assert p["rating"] and 0 < p["rating"] <= 5
    assert p["review_count"] and p["review_count"] > 0
    assert "Espresso Makinesi" in p["categories"]
    assert p["faq"]


def test_live_get_product_unknown():
    res = _call(karaca_get_product, "boyle-bir-urun-yok-12345")
    assert "error" in res


def test_live_category():
    res = _call(karaca_category_products, "6-kisilik-yemek-takimi", limit=5)
    assert "error" not in res, res.get("error")
    assert res["total"] and res["total"] > 20
    assert res["count"] == 5
    assert all(p["price_try"] and p["price_try"] > 0 for p in res["products"])


def test_live_list_categories():
    res = _call(karaca_list_categories)
    assert "error" not in res, res.get("error")
    names = [d["name"] for d in res["departments"]]
    assert "Sofra" in names and "Mutfak" in names
    assert len(res["departments"]) >= 6
    assert res["count"] >= 11


def test_live_price_stats():
    res = _call(karaca_price_stats, query="tencere", pages=1)
    assert "error" not in res, res.get("error")
    assert res["exact_match"] is True
    assert res["count"] == 40
    assert 0 < res["min_try"] <= res["median_try"] <= res["max_try"]
    assert res["in_stock"] > 0


def test_live_list_stores():
    res = _call(karaca_list_stores, city="İstanbul")
    assert "error" not in res, res.get("error")
    assert res["count"] >= 40
    assert all(s["city"] == "İstanbul" for s in res["stores"])
    assert all(s["phone"] for s in res["stores"])
    all_res = _call(karaca_list_stores)
    assert all_res["count"] >= 150


def test_live_health():
    res = _call(karaca_health)
    assert res["status"] == "ok", res

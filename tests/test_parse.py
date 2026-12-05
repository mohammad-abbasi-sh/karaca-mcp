"""Offline tests for karaca_mcp — parse recorded fixtures only, no network."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest  # noqa: E402

from karaca_mcp import http as H  # noqa: E402
from karaca_mcp import parse as P  # noqa: E402

FX = Path(__file__).resolve().parent / "fixtures"


def _load(name: str):
    return (FX / name).read_text(encoding="utf-8")


def test_search_tencere():
    res = P.parse_listing(_load("search-tencere.html"), query="tencere")
    assert res["total"] == 545
    assert res["exact_match"] is True
    assert len(res["items"]) == 40
    first = res["items"][0]
    assert first["name"] == "Emsan Belen 8 Parça Çelik Tencere Seti"
    assert first["slug"] == "emsan-belen-8-parca-celik-tencere-seti"
    assert first["url"] == (
        "https://www.karaca.com/urun/emsan-belen-8-parca-celik-tencere-seti"
    )
    assert first["price_try"] == 2999.0
    assert first["in_stock"] is True
    assert first["rating"] == 4.8
    assert first["review_count"] == 538
    assert first["image"].startswith("https://cdn.karaca.com/")
    assert all(i["name"] and i["price_try"] is not None for i in res["items"])
    assert all(0 < (i["rating"] or 0) <= 5 for i in res["items"])
    assert P.total_pages(res["total"]) == 14


def test_search_page2_no_overlap():
    p1 = P.parse_listing(_load("search-tencere.html"), query="tencere")
    p2 = P.parse_listing(_load("search-p2.html"), query="tencere")
    assert p2["total"] == 545
    assert len(p2["items"]) == 40
    assert p2["items"][0]["name"] == "Emsan Diagon 24 cm Derin Tencere"
    s1 = {i["slug"] for i in p1["items"]}
    s2 = {i["slug"] for i in p2["items"]}
    assert not (s1 & s2)


def test_search_no_match_fallback():
    res = P.parse_listing(
        _load("search-none.html"), query="xyzqqqnonexistent"
    )
    # The site returns HTTP 200 with 40 unrelated fallback products.
    assert res["exact_match"] is False
    assert len(res["items"]) == 40
    assert res["total"] == 431
    assert res["items"][0]["name"] == (
        "Ninja Sizzle Pro XL Indoor Grill Izgara Makinesi"
    )


def test_product_detail():
    res = P.parse_product(_load("detail.html"))
    assert res["name"] == (
        "Karaca Hatır Perfetto Espresso ve 5 Fincan Kapasiteli "
        "Türk Kahvesi Makinesi"
    )
    assert res["slug"] == (
        "karaca-hatir-perfetto-espresso-ve-turk-kahve-makinesi-inox"
    )
    assert res["price_try"] == 9999.0
    assert res["in_stock"] is True
    assert res["rating"] == 4.9
    assert res["review_count"] == 803
    assert res["sku"] == "8683650408857"
    assert res["brand"] == "Karaca"
    assert res["categories"] == [
        "Küçük Ev Aletleri",
        "Elektrikli İçecek Hazırlama",
        "Kahve Makineleri",
        "Espresso Makinesi",
    ]
    assert len(res["reviews"]) == 3
    assert res["reviews"][0]["date"] == "2026-02-21"
    assert "espresso" in res["reviews"][0]["body"].lower()
    assert len(res["faq"]) == 5
    assert "espresso" in res["faq"][0]["question"].lower()
    assert res["description"].startswith("Karaca Hatır Perfetto")


def test_category_listing():
    res = P.parse_listing(_load("cat.html"))
    assert res["total"] == 113
    assert res["exact_match"] is True
    assert len(res["items"]) == 40
    assert res["items"][0]["name"] == (
        "Karaca Forever Bone Antique 24 Parça 6 Kişilik Yemek Takımı"
    )
    assert P.total_pages(res["total"]) == 3


def test_categories_homepage():
    res = P.parse_categories(_load("home.html"))
    assert [d["name"] for d in res["departments"]] == [
        "Sofra", "Mutfak", "Küçük Ev Aletleri", "Ev ve Yaşam",
        "Hobi Eğlence", "Hediye",
    ]
    assert [d["slug"] for d in res["departments"]] == [
        "sofra-grubu", "mutfak-grubu", "kucuk-ev-aletleri",
        "ev-tekstili", "hobi", "hediye-lp",
    ]
    assert [c["name"] for c in res["collections"]] == [
        "Çeyiz Seti", "İndirimli Ürünler", "Çok Satan", "Markalar",
        "Kampanyalar",
    ]
    assert all(d["url"].startswith("https://www.karaca.com/")
               for d in res["departments"] + res["collections"])


def test_stores():
    stores = P.parse_stores(_load("stores.html"))
    assert len(stores) == 170
    assert len({s["city"] for s in stores}) == 55
    first = stores[0]
    assert first["name"] == "Adana M1 Real"
    assert first["city"] == "Adana"
    assert first["district"] == "Seyhan"
    assert first["latitude"] == 37.018
    assert first["longitude"] == 35.24381
    assert first["phone"] == "0850 432 9343"
    assert first["working_hours"] == "10:00 - 20:00"
    assert first["type"] == "Mağaza"
    ist = [s for s in stores if P.tr_fold(s["city"]) == "istanbul"]
    assert len(ist) == 47
    assert all(s["phone"] and s["working_hours"] for s in stores)
    assert sum(1 for s in stores if s["latitude"]) == 166


def test_tr_fold():
    assert P.tr_fold("İstanbul") == "istanbul"
    assert P.tr_fold("İzmir") == "izmir"
    assert P.tr_fold("Aydın") == "aydin"
    assert P.tr_fold("Şanlıurfa") == "sanliurfa"


def test_sort_validation():
    assert H._validate_sort("price_asc") == "price_asc"
    assert H._validate_sort("discount_rate.store_2") == "discount_rate.store_2"
    assert H._validate_sort(None) is None
    with pytest.raises(ValueError):
        H._validate_sort("bogus")


def test_segment_validation():
    assert H._validate_segment("6-kisilik-yemek-takimi", "category") == (
        "6-kisilik-yemek-takimi"
    )
    assert H._validate_segment(
        "emsan-belen-8-parca-celik-tencere-seti", "product"
    ) == "emsan-belen-8-parca-celik-tencere-seti"
    with pytest.raises(ValueError):
        H._validate_segment("", "category")
    with pytest.raises(ValueError):
        H._validate_segment("a/b", "category")
    with pytest.raises(ValueError):
        H._validate_segment("https://example.com/x", "category")

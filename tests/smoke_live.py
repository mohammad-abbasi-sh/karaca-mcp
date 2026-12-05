"""Daily smoke probe (CI): product search + one product + category +
departments + price stats + stores + health.

Run with:  python tests/smoke_live.py
Exit 0 = site reachable, exit 1 = blocked/error (visible in CI).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

# NOTE: the MCP stdio smoke needs the real environment (proxy vars);
# pass the full environment to any subprocess (see queue notes).
os.environ.setdefault("PYTHONUNBUFFERED", "1")

from karaca_mcp.server import (  # noqa: E402
    karaca_category_products,
    karaca_get_product,
    karaca_health,
    karaca_list_categories,
    karaca_list_stores,
    karaca_price_stats,
    karaca_search_products,
)


def main() -> int:
    try:
        res = json.loads(karaca_search_products("tencere", limit=5))
        assert "error" not in res, res.get("error")
        assert res["total"] > 100
        assert res["count"] == 5
        assert res["products"][0]["price_try"] > 0
        prod = json.loads(
            karaca_get_product(res["products"][0]["slug"])
        )
        assert "error" not in prod, prod.get("error")
        assert prod["product"]["price_try"] > 0
        assert prod["product"]["rating"] > 0
        cat = json.loads(
            karaca_category_products("6-kisilik-yemek-takimi", limit=5)
        )
        assert "error" not in cat, cat.get("error")
        assert cat["total"] > 20
        deps = json.loads(karaca_list_categories())
        assert "error" not in deps, deps.get("error")
        assert len(deps["departments"]) >= 6
        stats = json.loads(karaca_price_stats(query="tencere", pages=1))
        assert "error" not in stats, stats.get("error")
        assert stats["min_try"] > 0 and stats["max_try"] >= stats["min_try"]
        stores = json.loads(karaca_list_stores(city="Ankara"))
        assert "error" not in stores, stores.get("error")
        assert stores["count"] >= 10
        health = json.loads(karaca_health())
        assert health["status"] == "ok", health
        print(
            f"SMOKE OK: tencere total={res['total']} | "
            f"product {prod['product']['name'][:40]} "
            f"{prod['product']['price_try']} TRY rating={prod['product']['rating']} | "
            f"yemek-takimi total={cat['total']} | "
            f"departments={len(deps['departments'])} | "
            f"tencere min={stats['min_try']} median={stats['median_try']} max={stats['max_try']} TRY | "
            f"Ankara stores={stores['count']} | health ok"
        )
        return 0
    except Exception as e:  # noqa: BLE001 — smoke prints the failure
        print(f"SMOKE FAIL: {e}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

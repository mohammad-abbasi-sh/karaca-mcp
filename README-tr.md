# karaca-mcp 🇹🇷

[![mohammad-abbasi-sh/karaca-mcp MCP server](https://glama.ai/mcp/servers/mohammad-abbasi-sh/karaca-mcp/badges/score.svg)](https://glama.ai/mcp/servers/mohammad-abbasi-sh/karaca-mcp)

mcp-name: io.github.mohammad-abbasi-sh/karaca-mcp

**Karaca** (karaca.com) için resmi olmayan **salt okunur** MCP sunucusu — Türkiye'nin herkesin bildiği ev gereçleri perakendecisi: TL fiyatlı ürün arama, tam ürün detayı, kategori listeleri, departman dizini, fiyat istatistikleri ve 170 mağazanın tamamı.

> "Turkey MCP factory" (Sepehr tarzı pipeline) parçasıdır. Karaca ile bağlantısı yoktur.

## Yapay zekâ ajanları için

MCP istemci yapılandırmanıza ekleyin (stdio):

```json
{
  "mcpServers": {
    "karaca": {
      "command": "uvx",
      "args": ["karaca-mcp==0.1.0"]
    }
  }
}
```

Veya yerel çalıştırın: `python -m karaca_mcp.server` (`mcp<2`, `httpx` gerekir).

## Araçlar

| Araç | Açıklama |
|------|----------|
| `karaca_search_products` | Anahtar kelimeyle ürün arama — `query` örn. `tencere`, `yemek takımı`, `kahve makinesi` ("tencere" için 545 sonuç); `sort`: `price_asc`, `price_desc`, `sales_avg`, `total_wishlist`, `discount_rate.store_2`, `total_review.store_2`, `date_available` |
| `karaca_get_product` | Bir ürünün tam detayı — `product`: slug veya URL örn. `karaca-hatir-perfetto-espresso-ve-turk-kahve-makinesi-inox` |
| `karaca_category_products` | Bir kategorinin ürünleri — `category` örn. `6-kisilik-yemek-takimi`, `mutfak-grubu`, `kahve-makineleri` |
| `karaca_list_categories` | Departman dizini: 6 departman (Sofra, Mutfak, Küçük Ev Aletleri, Ev ve Yaşam, Hobi Eğlence, Hediye) + özel koleksiyonlar |
| `karaca_price_stats` | Bir sorgu veya kategori için fiyat istatistikleri: en düşük / medyan / ortalama / en yüksek TL fiyatı, stok oranı, ürün sayısı |
| `karaca_list_stores` | 170 Karaca mağazasının tamamı (55 il) — adres, telefon, koordinat, çalışma saatleri; `city` ile filtre örn. `İstanbul` (47 mağaza) |
| `karaca_health` | Karaca'ya şu anda erişilip erişilemediğini kontrol eder |

Örnek çıktı (`karaca_search_products` / "tencere"):

```json
{"name": "Emsan Belen 8 Parça Çelik Tencere Seti", "price_try": 2999.0,
 "rating": 4.8, "review_count": 538, "in_stock": true,
 "url": "https://www.karaca.com/urun/emsan-belen-8-parca-celik-tencere-seti"}
```

Örnek çıktı (`karaca_get_product` / Hatır Perfetto):

```json
{"name": "Karaca Hatır Perfetto Espresso ve 5 Fincan Kapasiteli Türk Kahvesi Makinesi",
 "price_try": 9999.0, "rating": 4.9, "review_count": 803,
 "categories": ["Küçük Ev Aletleri", "Elektrikli İçecek Hazırlama", "Kahve Makineleri", "Espresso Makinesi"]}
```

Notlar:
- Veriler sitenin kendi sunucu-tarafı sayfalarından gelir (anahtar yok, giriş yok): listeler schema.org ItemList JSON-LD taşır (sayfa başına 40 ürün: ad, TL fiyatı, stok durumu, puan, yorum sayısı), detay sayfaları Product JSON-LD (açıklama, sku, marka, fiyat, puan, yorumlar) + BreadcrumbList kategori yolu ve FAQPage taşır.
- Dürüst sınırlar, hepsi 2026-12-05'te canlı doğrulandı: eşleşme olmayan bir arama HTTP 200 ile 40 yedek (çok satan) ürün döndürür — araçlar bu durumda `exact_match=false` bildirir (isim kontrolüyle belirlenir), bu yüzden sonuç listesine güvenmeden önce bu alana bakın; fiyatlar sitenin JSON-LD'sindeki güncel liste fiyatlarıdır (indirim geçmişi yok, varyant başına fiyat yok); yorum metni detay sayfasındaki ilk 3 yorumla sınırlıdır; mağaza saatleri sitenin yayınladığı Pazartesi–Pazar aralığıdır. Listeler sayfa başına 40 ürün gösterir.
- Site, tarayıcı User-Agent ile düz HTTP 200 döndürür (bot duvarı yok), bu yüzden aktarım düz httpx'tir. İstekler ~1 sn arayla yapılır.
- Fiyatlar canlı TL fiyatlarıdır ve kampanyalarla değişir — satın almadan önce resmi siteden fiyat ve stok durumunu doğrulayın.

## Geliştirme

```bash
python3 -m venv .venv && .venv/bin/pip install "mcp<2" "httpx>=0.27" pytest
.venv/bin/python -m pytest tests/test_parse.py -q   # çevrimdışı, kayıtlı fixture'lar
.venv/bin/python -m pytest tests/test_live.py -q    # canlı, karaca.com'a karşı
.venv/bin/python tests/smoke_live.py                # günlük duman testi
```

## Lisans

[PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0/) — kişisel ve ticari olmayan kullanım için ücretsizdir; ticari kullanım için ayrı bir lisans gerekir.

Built by [Mohammad Abbasi](https://github.com/mohammad-abbasi-sh) — [Almanibama](https://almanibama.ir) · [mabbasi.ir](https://mabbasi.ir)

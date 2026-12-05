# karaca-mcp 🇹🇷

[![mohammad-abbasi-sh/karaca-mcp MCP server](https://glama.ai/mcp/servers/mohammad-abbasi-sh/karaca-mcp/badges/score.svg)](https://glama.ai/mcp/servers/mohammad-abbasi-sh/karaca-mcp)

mcp-name: io.github.mohammad-abbasi-sh/karaca-mcp

سرور MCP غیررسمی و **فقط‌خواندنی** برای **Karaca** (karaca.com) — خرده‌فروش معروف لوازم خانه در ترکیه: جستجوی محصول با قیمت به لیر، جزئیات کامل محصول، فهرست دسته‌ها، فهرست دپارتمان‌ها، آمار قیمت و هر ۱۷۰ فروشگاه.

> بخشی از «Turkey MCP factory» (خط تولید به سبک Sepehr). وابسته به Karaca نیست.

## برای ایجنت‌های هوش مصنوعی

به پیکربندی کلاینت MCP خود اضافه کنید (stdio):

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

یا به‌صورت محلی اجرا کنید: `python -m karaca_mcp.server` (نیازمند `mcp<2` و `httpx`).

## ابزارها

| ابزار | توضیح |
|------|-------|
| `karaca_search_products` | جستجوی محصول با کلیدواژه — `query` مثل `tencere`، `yemek takımı`، `kahve makinesi` (برای «tencere» ۵۴۵ نتیجه)؛ `sort`: ‏`price_asc`، ‏`price_desc`، ‏`sales_avg`، ‏`total_wishlist`، ‏`discount_rate.store_2`، ‏`total_review.store_2`، ‏`date_available` |
| `karaca_get_product` | جزئیات کامل یک محصول — `product`: اسلاگ یا URL مثل `karaca-hatir-perfetto-espresso-ve-turk-kahve-makinesi-inox` |
| `karaca_category_products` | محصولات یک دسته — `category` مثل `6-kisilik-yemek-takimi`، `mutfak-grubu`، `kahve-makineleri` |
| `karaca_list_categories` | فهرست دپارتمان‌ها: ۶ دپارتمان (Sofra، Mutfak، Küçük Ev Aletleri، Ev ve Yaşam، Hobi Eğlence، Hediye) + مجموعه‌های ویژه |
| `karaca_price_stats` | آمار قیمت برای یک جستجو یا دسته: کمترین / میانه / میانگین / بیشترین قیمت به لیر، سهم موجودی، تعداد کالا |
| `karaca_list_stores` | هر ۱۷۰ فروشگاه Karaca (۵۵ استان) با آدرس، تلفن، مختصات و ساعات کاری؛ فیلتر با `city` مثل `İstanbul` (۴۷ فروشگاه) |
| `karaca_health` | بررسی اینکه Karaca در حال حاضر در دسترس است یا نه |

خروجی نمونه (`karaca_search_products` / «tencere»):

```json
{"name": "Emsan Belen 8 Parça Çelik Tencere Seti", "price_try": 2999.0,
 "rating": 4.8, "review_count": 538, "in_stock": true,
 "url": "https://www.karaca.com/urun/emsan-belen-8-parca-celik-tencere-seti"}
```

خروجی نمونه (`karaca_get_product` / Hatır Perfetto):

```json
{"name": "Karaca Hatır Perfetto Espresso ve 5 Fincan Kapasiteli Türk Kahvesi Makinesi",
 "price_try": 9999.0, "rating": 4.9, "review_count": 803,
 "categories": ["Küçük Ev Aletleri", "Elektrikli İçecek Hazırlama", "Kahve Makineleri", "Espresso Makinesi"]}
```

نکته‌ها:
- داده‌ها از صفحات رندرشدهٔ سمت سرور خود سایت می‌آیند (بدون کلید، بدون ورود): فهرست‌ها JSON-LD از نوع schema.org ItemList دارند (۴۰ محصول در هر صفحه: نام، قیمت به لیر، وضعیت موجودی، امتیاز، تعداد نظر) و صفحات جزئیات JSON-LD از نوع Product دارند (توضیح، sku، برند، قیمت، امتیاز، نظرات) به‌همراه مسیر دسته (BreadcrumbList) و پرسش‌های متداول (FAQPage).
- محدودیت‌های صادقانه، همه در ۲۰۲۶-۱۲-۰۵ به‌صورت زنده بررسی شده‌اند: جستجویی بدون نتیجه، HTTP 200 با ۴۰ محصول جایگزین (پرفروش‌ها) برمی‌گرداند — ابزارها در این حالت `exact_match=false` گزارش می‌دهند (با بررسی نام تعیین می‌شود)، پس پیش از اعتماد به فهرست نتایج این پرچم را بررسی کنید؛ قیمت‌ها، قیمت‌های جاری فهرست در JSON-LD سایت هستند (بدون سابقهٔ تخفیف، بدون قیمت به‌ازای هر تنوع)؛ متن نظرات به ۳ نظر اول صفحهٔ جزئیات محدود است؛ ساعات فروشگاه‌ها بازهٔ دوشنبه تا یکشنبه‌ای است که سایت منتشر می‌کند. فهرست‌ها ۴۰ کالا در هر صفحه نشان می‌دهند.
- سایت با User-Agent مرورگر، HTTP 200 ساده برمی‌گرداند (بدون دیوار ربات)، پس انتقال با httpx ساده است. درخواست‌ها با فاصلهٔ حدود ۱ ثانیه ارسال می‌شوند.
- قیمت‌ها قیمت‌های زنده به لیر هستند و با کمپین‌ها تغییر می‌کنند — پیش از خرید، قیمت و موجودی را در سایت رسمی بررسی کنید.

## توسعه

```bash
python3 -m venv .venv && .venv/bin/pip install "mcp<2" "httpx>=0.27" pytest
.venv/bin/python -m pytest tests/test_parse.py -q   # آفلاین، با فیکسچرهای ضبط‌شده
.venv/bin/python -m pytest tests/test_live.py -q    # زنده، در برابر karaca.com
.venv/bin/python tests/smoke_live.py                # تست دود روزانه
```

## مجوز

[PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0/) — برای استفادهٔ شخصی و غیرتجاری رایگان است؛ استفادهٔ تجاری به مجوز جداگانه نیاز دارد.

Built by [Mohammad Abbasi](https://github.com/mohammad-abbasi-sh) — [Almanibama](https://almanibama.ir) · [mabbasi.ir](https://mabbasi.ir)

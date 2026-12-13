#!/usr/bin/env python3
"""Cập nhật sản phẩm, giá và link affiliate Shopee cho trang quà tặng.

Chỉ dùng thư viện chuẩn của Python 3. Ba cách dùng:

1) Tự động qua Shopee Affiliate Open API (khuyên dùng, cập nhật giá thật):
     export SHOPEE_APP_ID=...        # lấy ở affiliate.shopee.vn > Open API
     export SHOPEE_APP_SECRET=...
     python3 tools/shopee_sync.py api
   Với mỗi loại quà, script tìm sản phẩm bán chạy theo `keyword` trong
   data/catalog.js, lọc theo đánh giá, rồi lấy giá hiện tại, ảnh, tên shop
   và `offerLink` (link affiliate đã gắn mã của bạn). Sản phẩm ghim trong
   data/seed.json cũng được cập nhật giá + link.

2) Không có API: tạo link thủ công bằng công cụ "Custom Link" hàng loạt:
     python3 tools/shopee_sync.py export-csv links.csv
   Tải links.csv lên affiliate.shopee.vn (Custom Link > tạo hàng loạt),
   tải file kết quả về, rồi:
     python3 tools/shopee_sync.py import-csv ket-qua.csv

3) Chỉ dựng lại data/products.js (+ data/trends.js) từ seed/trends.json:
     python3 tools/shopee_sync.py build

Quản lý hàng hoá (dùng bởi skill "cap-nhat-qua-tang" hoặc chạy tay):
     python3 tools/shopee_sync.py add --category nuoc-hoa --url <link shopee> --name "..."
     python3 tools/shopee_sync.py remove <itemId> [--reason "..."]
     python3 tools/shopee_sync.py check [--prune]   # tìm/xoá hàng đã bị gỡ (cần API)
     python3 tools/shopee_sync.py list
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG_JS = ROOT / "data" / "catalog.js"
SEED_JSON = ROOT / "data" / "seed.json"
PRODUCTS_JS = ROOT / "data" / "products.js"
TRENDS_JSON = ROOT / "data" / "trends.json"
TRENDS_JS = ROOT / "data" / "trends.js"
REMOVED_JSON = ROOT / "data" / "removed.json"

API_URL = os.environ.get("SHOPEE_API_URL", "https://open-api.affiliate.shopee.vn/graphql")

# sortType của productOfferV2: 1 liên quan, 2 bán chạy, 3 giá giảm dần,
# 4 giá tăng dần, 5 hoa hồng cao nhất.
OFFER_FIELDS = """
  itemId shopId productName shopName
  price priceMin priceMax
  imageUrl productLink offerLink
  sales ratingStar commissionRate
"""


# ---------------------------------------------------------------- dữ liệu

def load_categories() -> list[dict]:
    """Đọc id + keyword từ data/catalog.js (không cần chạy JS)."""
    text = CATALOG_JS.read_text(encoding="utf-8")
    cats = re.findall(r'\{\s*id:\s*"([^"]+)",\s*name:\s*"([^"]+)",\s*icon:\s*"[^"]*",\s*keyword:\s*"([^"]+)"', text)
    return [{"id": i, "name": n, "keyword": k} for i, n, k in cats]


def load_seed() -> list[dict]:
    return json.loads(SEED_JSON.read_text(encoding="utf-8")) if SEED_JSON.exists() else []


def save_seed(seed: list[dict]) -> None:
    SEED_JSON.write_text(json.dumps(seed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_products(products: list[dict], source: str) -> None:
    payload = {
        "updatedAt": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "source": source,
        "items": products,
    }
    PRODUCTS_JS.write_text(
        "// File sinh tự động bởi tools/shopee_sync.py. Đừng sửa tay.\n"
        "window.PRODUCTS = " + json.dumps(payload, ensure_ascii=False, indent=1) + ";\n",
        encoding="utf-8",
    )
    priced = sum(1 for p in products if p.get("price"))
    linked = sum(1 for p in products if p.get("affiliateLink"))
    print(f"Đã ghi {len(products)} sản phẩm ({priced} có giá, {linked} có link affiliate) vào {PRODUCTS_JS.relative_to(ROOT)}")


def seed_to_product(s: dict) -> dict:
    return {
        "category": s["category"],
        "name": s["name"],
        "itemId": s["itemId"],
        "shopId": s["shopId"],
        "url": s["url"],
        "affiliateLink": s.get("affiliateLink"),
        "price": s.get("price"),
        "priceMax": s.get("priceMax"),
        "image": s.get("image"),
        "shop": s.get("shop"),
        "sold": s.get("sold"),
        "rating": s.get("rating"),
        "note": s.get("note"),
        "pinned": True,
    }


# ---------------------------------------------------------------- API

class ShopeeAffiliate:
    def __init__(self, app_id: str, secret: str, url: str = API_URL):
        self.app_id, self.secret, self.url = app_id, secret, url

    def query(self, gql: str) -> dict:
        body = json.dumps({"query": gql}, separators=(",", ":"))
        ts = str(int(time.time()))
        sig = hashlib.sha256((self.app_id + ts + body + self.secret).encode("utf-8")).hexdigest()
        req = urllib.request.Request(
            self.url,
            data=body.encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"SHA256 Credential={self.app_id}, Timestamp={ts}, Signature={sig}",
            },
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read().decode("utf-8"))
        if data.get("errors"):
            raise RuntimeError(json.dumps(data["errors"], ensure_ascii=False))
        return data["data"]

    def search(self, keyword: str, sort_type: int, limit: int) -> list[dict]:
        kw = json.dumps(keyword, ensure_ascii=False)
        q = f"{{ productOfferV2(keyword: {kw}, sortType: {sort_type}, page: 1, limit: {limit}) {{ nodes {{ {OFFER_FIELDS} }} }} }}"
        return self.query(q)["productOfferV2"]["nodes"] or []

    def item(self, shop_id: int, item_id: int) -> dict | None:
        q = f"{{ productOfferV2(shopId: {shop_id}, itemId: {item_id}, page: 1, limit: 1) {{ nodes {{ {OFFER_FIELDS} }} }} }}"
        nodes = self.query(q)["productOfferV2"]["nodes"] or []
        return nodes[0] if nodes else None

    def short_link(self, url: str, sub_id: str) -> str:
        u = json.dumps(url)
        s = json.dumps(sub_id)
        q = f"mutation {{ generateShortLink(input: {{ originUrl: {u}, subIds: [{s}] }}) {{ shortLink }} }}"
        return self.query(q)["generateShortLink"]["shortLink"]


def _num(v):
    try:
        return round(float(v)) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def node_to_product(n: dict, category: str, pinned: bool = False, name: str | None = None) -> dict:
    return {
        "category": category,
        "name": name or n.get("productName"),
        "itemId": int(n["itemId"]),
        "shopId": int(n["shopId"]),
        "url": n.get("productLink") or f"https://shopee.vn/product/{n['shopId']}/{n['itemId']}",
        "affiliateLink": n.get("offerLink"),
        "price": _num(n.get("priceMin") or n.get("price")),
        "priceMax": _num(n.get("priceMax")),
        "image": n.get("imageUrl"),
        "shop": n.get("shopName"),
        "sold": n.get("sales"),
        "rating": float(n["ratingStar"]) if n.get("ratingStar") else None,
        "pinned": pinned,
    }


def cmd_api(args) -> int:
    app_id, secret = os.environ.get("SHOPEE_APP_ID"), os.environ.get("SHOPEE_APP_SECRET")
    if not app_id or not secret:
        print("Thiếu SHOPEE_APP_ID / SHOPEE_APP_SECRET. Xem README.md.", file=sys.stderr)
        return 2
    api = ShopeeAffiliate(app_id, secret)
    products: list[dict] = []
    seen: set[int] = set()

    # 1) sản phẩm ghim trong seed.json: cập nhật giá + link
    for s in load_seed():
        try:
            n = api.item(s["shopId"], s["itemId"])
        except Exception as e:  # noqa: BLE001
            print(f"  ! {s['name']}: {e}", file=sys.stderr)
            n = None
        if n is None:
            print(f"  - bỏ qua (hết hàng hoặc không còn trong chương trình affiliate): {s['name']}")
            continue
        p = node_to_product(n, s["category"], pinned=True, name=s["name"])
        p["note"] = s.get("note")
        products.append(p)
        seen.add(p["itemId"])

    # 2) tìm thêm sản phẩm bán chạy theo từng loại quà
    for cat in load_categories():
        try:
            nodes = api.search(cat["keyword"], args.sort, args.limit)
        except Exception as e:  # noqa: BLE001
            print(f"  ! {cat['name']}: {e}", file=sys.stderr)
            continue
        added = 0
        for n in nodes:
            if added >= args.per_category:
                break
            if int(n["itemId"]) in seen:
                continue
            if n.get("ratingStar") and float(n["ratingStar"]) < args.min_rating:
                continue
            products.append(node_to_product(n, cat["id"]))
            seen.add(int(n["itemId"]))
            added += 1
        print(f"  {cat['name']}: +{added}")

    # 3) (tuỳ chọn) đổi sang link rút gọn có subId theo loại quà để xem thống kê
    if args.short_links:
        for p in products:
            try:
                p["affiliateLink"] = api.short_link(p["url"], p["category"].replace("-", ""))
            except Exception as e:  # noqa: BLE001
                print(f"  ! shortlink {p['name']}: {e}", file=sys.stderr)

    write_products(products, "shopee-affiliate-api")
    write_trends()
    return 0


# ---------------------------------------------------------------- CSV

def cmd_export_csv(args) -> int:
    with open(args.file, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Original Link", "Sub_id1"])
        for s in load_seed():
            w.writerow([s["url"], s["category"].replace("-", "")])
    print(f"Đã ghi {args.file}. Tải lên affiliate.shopee.vn > Custom Link (tạo hàng loạt).")
    return 0


def cmd_import_csv(args) -> int:
    seed = load_seed()
    by_item = {s["itemId"]: s for s in seed}
    n = 0
    with open(args.file, newline="", encoding="utf-8-sig") as f:
        for row in csv.reader(f):
            orig = next((c for c in row if "shopee.vn/" in c and "s.shopee" not in c), None)
            short = next((c for c in row if re.match(r"https?://(s\.shopee\.vn|shope\.ee)/", c.strip())), None)
            if not orig or not short:
                continue
            m = re.search(r"product/(\d+)/(\d+)|-i\.(\d+)\.(\d+)", orig)
            if not m:
                continue
            item = int(m.group(2) or m.group(4))
            if item in by_item:
                by_item[item]["affiliateLink"] = short.strip()
                n += 1
    save_seed(seed)
    print(f"Đã gắn {n} link affiliate vào data/seed.json")
    return cmd_build(args)


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def parse_shopee_url(url: str) -> tuple[int, int]:
    m = re.search(r"product/(\d+)/(\d+)|-i\.(\d+)\.(\d+)|/(\d+)/(\d+)(?:[/?#]|$)", url)
    if not m:
        raise ValueError(f"Không đọc được shopId/itemId từ link: {url}")
    g = [x for x in m.groups() if x]
    return int(g[0]), int(g[1])


def log_removed(entries: list[dict]) -> None:
    old = json.loads(REMOVED_JSON.read_text(encoding="utf-8")) if REMOVED_JSON.exists() else []
    REMOVED_JSON.write_text(json.dumps(old + entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_trends() -> None:
    if not TRENDS_JSON.exists():
        return
    data = json.loads(TRENDS_JSON.read_text(encoding="utf-8"))
    TRENDS_JS.write_text(
        "// File sinh tự động từ data/trends.json bởi tools/shopee_sync.py. Đừng sửa tay.\n"
        "window.TRENDS = " + json.dumps(data, ensure_ascii=False, indent=1) + ";\n",
        encoding="utf-8",
    )
    print(f"Đã ghi {len(data.get('items', []))} xu hướng vào {TRENDS_JS.relative_to(ROOT)}")


def cmd_add(args) -> int:
    cats = {c["id"] for c in load_categories()}
    if args.category not in cats:
        print(f"Loại quà '{args.category}' chưa có trong data/catalog.js. Có: {', '.join(sorted(cats))}", file=sys.stderr)
        return 2
    shop_id, item_id = parse_shopee_url(args.url)
    seed = load_seed()
    if any(s["itemId"] == item_id for s in seed):
        print(f"Đã có sản phẩm {item_id}, bỏ qua.")
        return 0
    entry = {"category": args.category, "name": args.name, "shopId": shop_id, "itemId": item_id,
             "url": f"https://shopee.vn/product/{shop_id}/{item_id}", "affiliateLink": args.affiliate_link,
             "addedAt": _now()}
    if args.price:
        entry["price"] = args.price
    if args.note:
        entry["note"] = args.note
    seed.append(entry)
    save_seed(seed)
    print(f"Đã thêm: [{args.category}] {args.name} ({item_id})")
    return cmd_build(args)


def cmd_remove(args) -> int:
    seed = load_seed()
    ids = {int(x) for x in args.item_ids}
    gone = [s for s in seed if s["itemId"] in ids]
    if not gone:
        print("Không tìm thấy sản phẩm nào khớp.", file=sys.stderr)
        return 1
    save_seed([s for s in seed if s["itemId"] not in ids])
    log_removed([{**g, "removedAt": _now(), "reason": args.reason} for g in gone])
    for g in gone:
        print(f"Đã xoá: [{g['category']}] {g['name']} ({g['itemId']})")
    return cmd_build(args)


def cmd_check(args) -> int:
    app_id, secret = os.environ.get("SHOPEE_APP_ID"), os.environ.get("SHOPEE_APP_SECRET")
    if not app_id or not secret:
        print("Cần SHOPEE_APP_ID / SHOPEE_APP_SECRET để kiểm tra hàng còn bán.\n"
              "Không có API: mở từng link trong `list` bằng trình duyệt rồi dùng `remove`.", file=sys.stderr)
        return 2
    api = ShopeeAffiliate(app_id, secret)
    seed, dead = load_seed(), []
    for s in seed:
        try:
            n = api.item(s["shopId"], s["itemId"])
        except Exception as e:  # noqa: BLE001
            print(f"  ? lỗi khi kiểm tra {s['name']}: {e}", file=sys.stderr)
            continue
        if n is None:
            dead.append(s)
            print(f"  ✗ đã gỡ / ngừng affiliate: [{s['category']}] {s['name']} ({s['itemId']})")
    print(f"{len(dead)}/{len(seed)} sản phẩm không còn bán.")
    if dead and args.prune:
        ids = {d["itemId"] for d in dead}
        save_seed([s for s in seed if s["itemId"] not in ids])
        log_removed([{**d, "removedAt": _now(), "reason": "check: không còn trên Shopee Affiliate"} for d in dead])
        print("Đã xoá khỏi data/seed.json (ghi lại trong data/removed.json).")
        return cmd_build(args)
    return 0


def cmd_list(_args) -> int:
    for s in load_seed():
        print(f"{s['itemId']}\t{s['category']}\t{s['url']}\t{s['name']}")
    return 0


def cmd_build(_args) -> int:
    write_products([seed_to_product(s) for s in load_seed()], "seed")
    write_trends()
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("api", help="lấy giá + link affiliate qua Shopee Affiliate Open API")
    a.add_argument("--per-category", type=int, default=4, help="số sản phẩm tìm thêm cho mỗi loại quà")
    a.add_argument("--limit", type=int, default=30, help="số kết quả lấy về mỗi lần tìm")
    a.add_argument("--sort", type=int, default=2, help="sortType (2 = bán chạy)")
    a.add_argument("--min-rating", type=float, default=4.6)
    a.add_argument("--short-links", action="store_true", help="tạo link rút gọn s.shopee.vn kèm subId")
    a.set_defaults(func=cmd_api)

    e = sub.add_parser("export-csv", help="xuất link gốc để tạo Custom Link hàng loạt")
    e.add_argument("file")
    e.set_defaults(func=cmd_export_csv)

    i = sub.add_parser("import-csv", help="nhập file kết quả Custom Link")
    i.add_argument("file")
    i.set_defaults(func=cmd_import_csv)

    b = sub.add_parser("build", help="dựng data/products.js từ data/seed.json")
    b.set_defaults(func=cmd_build)

    ad = sub.add_parser("add", help="thêm sản phẩm ghim vào data/seed.json")
    ad.add_argument("--category", required=True)
    ad.add_argument("--url", required=True, help="link sản phẩm shopee.vn")
    ad.add_argument("--name", required=True)
    ad.add_argument("--price", type=int, help="giá tham khảo (đồng), nếu chưa có API")
    ad.add_argument("--affiliate-link")
    ad.add_argument("--note", help="vì sao chọn (xu hướng, nguồn)")
    ad.set_defaults(func=cmd_add)

    rm = sub.add_parser("remove", help="xoá sản phẩm khỏi data/seed.json")
    rm.add_argument("item_ids", nargs="+")
    rm.add_argument("--reason", default="xoá thủ công")
    rm.set_defaults(func=cmd_remove)

    ck = sub.add_parser("check", help="tìm sản phẩm đã bị gỡ (cần API)")
    ck.add_argument("--prune", action="store_true", help="xoá luôn các sản phẩm đã bị gỡ")
    ck.set_defaults(func=cmd_check)

    ls = sub.add_parser("list", help="liệt kê sản phẩm ghim")
    ls.set_defaults(func=cmd_list)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

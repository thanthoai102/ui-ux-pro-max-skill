---
name: cap-nhat-qua-tang
description: Cập nhật trang tư vấn quà tặng phụ nữ (projects/qua-tang-phu-nu) - nghiên cứu xu hướng quà trên mạng xã hội, thêm sản phẩm Shopee mới, xoá hàng đã bị gỡ, cập nhật giá và link affiliate. Dùng khi người dùng nói "cập nhật quà", "xem xu hướng quà", "làm mới hàng hoá", "xoá hàng đã gỡ" hoặc gõ /cap-nhat-qua-tang.
---

# Cập nhật trang "Tặng Gì Cho Nàng"

Thư mục dự án: `projects/qua-tang-phu-nu/`. Mọi lệnh dưới đây chạy từ thư mục đó.

| File | Ai sửa |
|---|---|
| `data/catalog.js` | Claude sửa trực tiếp: dịp lễ, người nhận, loại quà (lời khuyên, mẹo, `keyword`) |
| `data/trends.json` | Claude ghi: xu hướng quà hiện tại kèm nguồn |
| `data/seed.json` | Chỉ sửa qua `tools/shopee_sync.py add/remove/check` |
| `data/products.js`, `data/trends.js`, `data/removed.json` | Sinh tự động, không sửa tay |

Người dùng có thể giới hạn phạm vi (ví dụ "chỉ dịp 8/3", "chỉ xoá hàng đã gỡ"). Chỉ làm các bước được yêu cầu; mặc định làm cả 5 bước.

## Bước 1 - Nghiên cứu xu hướng

1. Xác định dịp lễ sắp tới trong 60 ngày (xem `date` trong `data/catalog.js`) và dịp người dùng nêu.
2. Tìm kiếm bằng tiếng Việt và tiếng Anh, ưu tiên nguồn trong 3 tháng gần nhất:
   - Mạng xã hội: TikTok (hashtag #quatang, #qua8thang3, #qua2010, #noel...), Threads, Facebook group review quà, YouTube Shorts, Instagram.
   - Báo, blog: Shopee Blog, Kenh14, Tuổi Trẻ, VnExpress, các trang review quà.
   - Nếu có tool deep research hoặc subagent và người dùng yêu cầu "deep search", dùng nó; nếu không, tự chạy nhiều lượt WebSearch song song.
3. Chỉ ghi nhận một xu hướng khi có ít nhất một nguồn cụ thể đọc được. Không bịa số liệu, lượt xem hay giá.

## Bước 2 - Ghi `data/trends.json`

Ghi đè toàn bộ file theo mẫu (giữ 3-8 xu hướng mạnh nhất, bỏ xu hướng đã cũ):

```json
{
  "updatedAt": "YYYY-MM-DD",
  "summary": "1-2 câu tóm tắt mùa quà hiện tại",
  "items": [
    {
      "title": "Tên xu hướng ngắn",
      "summary": "Vì sao đang hot, hợp hoàn cảnh nào (1-2 câu)",
      "category": "id loại quà trong catalog.js",
      "occasions": ["giang-sinh"],
      "recipients": ["nguoi-yeu"],
      "sources": ["https://..."]
    }
  ]
}
```

- `occasions`, `recipients` phải là id có trong `catalog.js`.
- Xu hướng không khớp loại quà nào: thêm loại quà mới vào `categories` trong `catalog.js` (đủ các trường `id, name, icon, keyword, occasions, recipients, budgets, advice, tips`; `icon` chọn trong danh sách `ICONS` của `assets/app.js`, không có thì dùng `gift`). Cập nhật `occasions`/`recipients`/`advice` của loại quà cũ nếu nghiên cứu cho thấy hoàn cảnh phù hợp đã thay đổi.

## Bước 3 - Thêm sản phẩm mới

Với mỗi xu hướng và mỗi loại quà còn ít hơn 3 sản phẩm:

1. Tìm sản phẩm thật trên Shopee: nếu có `SHOPEE_APP_ID`/`SHOPEE_APP_SECRET`, bước 5 sẽ tự tìm hàng bán chạy theo `keyword`; nếu không, WebSearch với `allowed_domains: ["shopee.vn"]`. Chỉ chọn link có dạng `-i.<shopId>.<itemId>` hoặc `product/<shopId>/<itemId>`; bỏ link `verify/traffic`, `sv.shopee.vn` (video), link shop.
2. Ưu tiên Shopee Mall / shop chính hãng, tên sản phẩm rõ ràng, không phải hàng nhái thương hiệu.
3. Thêm từng món:
   ```bash
   python3 tools/shopee_sync.py add --category <id> --url "<link>" --name "<tên ngắn gọn, viết hoa đúng>" --note "<xu hướng / nguồn>"
   ```
   Chỉ truyền `--price` khi đã thấy giá thật trên trang Shopee hôm nay.

## Bước 4 - Xoá hàng đã gỡ

- Có API: `python3 tools/shopee_sync.py check --prune` (xoá và ghi lại vào `data/removed.json`).
- Không có API: nếu có công cụ trình duyệt (Claude in Chrome hoặc trình duyệt tích hợp), mở từng link trong `python3 tools/shopee_sync.py list`; trang báo "Sản phẩm không tồn tại" / đã bị xoá thì chạy `python3 tools/shopee_sync.py remove <itemId> --reason "đã gỡ khỏi Shopee"`. Không có trình duyệt thì báo người dùng là bước này cần API hoặc trình duyệt, không đoán.
- Cũng xoá món không còn hợp xu hướng nếu người dùng yêu cầu, với `--reason` rõ ràng.

## Bước 5 - Giá, link affiliate và kiểm tra

1. Có khoá API: `python3 tools/shopee_sync.py api --short-links`. Không có: `python3 tools/shopee_sync.py build`.
2. Kiểm tra trang bằng Playwright (mở `index.html` qua `file://`): không lỗi console, mục "Xu hướng quà đang hot" hiện đúng, mỗi loại quà có sản phẩm.
3. Commit trên nhánh tính năng (không đẩy thẳng `main`), mở hoặc cập nhật PR.

## Báo cáo cho người dùng

Ngắn gọn, tiếng Việt: các xu hướng mới (kèm link nguồn), số sản phẩm đã thêm / xoá (kèm lý do), loại quà mới nếu có, và việc còn thiếu (ví dụ chưa có khoá API nên chưa có giá).

# Tặng Gì Cho Nàng – trang tư vấn quà tặng phụ nữ

Trang tĩnh (HTML/CSS/JS thuần, không cần build) gợi ý quà tặng phụ nữ theo
**dịp lễ → người nhận → ngân sách**. Mỗi loại quà có lời khuyên khi chọn và dẫn
tới sản phẩm Shopee thật, gắn link tiếp thị liên kết (affiliate) của bạn.

Mở thử: mở `index.html` bằng trình duyệt (chạy được cả khi mở file trực tiếp).

## Cấu trúc

| File | Vai trò |
|---|---|
| `index.html`, `assets/` | Giao diện |
| `data/catalog.js` | Nội dung tư vấn: dịp lễ, người nhận, ngân sách, 10 loại quà (lời khuyên, mẹo, từ khoá Shopee) |
| `data/trends.json` | Xu hướng quà hiện tại kèm nguồn (hiện ở mục "Xu hướng quà đang hot") |
| `data/seed.json` | 30 sản phẩm Shopee được chọn sẵn (ghim), mỗi loại quà 3 món |
| `data/products.js` | Dữ liệu trang đang hiển thị (sinh tự động, đừng sửa tay) |
| `tools/shopee_sync.py` | Lấy giá thật + tạo link affiliate (Python 3, không cần cài thêm gì) |

## Nhờ Claude cập nhật xu hướng và hàng hoá

Dự án có sẵn skill `projects/qua-tang-phu-nu/.claude/skills/cap-nhat-qua-tang` (để riêng trong thư mục dự án, không lẫn vào bộ skill mà repo phát hành). Trong Claude Code mở repo này, chỉ cần nói:

- "Cập nhật quà tặng" hoặc `/cap-nhat-qua-tang`: nghiên cứu xu hướng trên TikTok, Threads,
  Facebook, báo/blog; ghi `data/trends.json`; thêm sản phẩm Shopee mới; xoá hàng đã gỡ;
  cập nhật giá + link; kiểm tra trang và mở PR.
- "Xem xu hướng quà 8/3 cho mẹ", "Chỉ xoá hàng đã gỡ"... để giới hạn phạm vi.

Các lệnh skill dùng (cũng chạy tay được):

```bash
python3 tools/shopee_sync.py add --category nuoc-hoa --url "<link shopee>" --name "Tên" --note "vì sao chọn"
python3 tools/shopee_sync.py remove <itemId> --reason "đã gỡ khỏi Shopee"
python3 tools/shopee_sync.py check --prune    # tự tìm và xoá hàng đã bị gỡ (cần khoá API)
python3 tools/shopee_sync.py list
```

Hàng bị xoá được ghi lại trong `data/removed.json`.

## Gắn link affiliate và giá thật

### Cách 1 – Tự động qua Shopee Affiliate Open API (khuyên dùng)

1. Đăng ký tại <https://affiliate.shopee.vn> và chờ duyệt.
2. Vào mục **Open API** để lấy **App ID** và **Secret**.
3. Chạy:

   ```bash
   export SHOPEE_APP_ID=xxxxxxxx
   export SHOPEE_APP_SECRET=xxxxxxxx
   python3 tools/shopee_sync.py api                 # giá, ảnh, lượt bán + link affiliate
   python3 tools/shopee_sync.py api --short-links   # thêm link s.shopee.vn có subId theo loại quà
   ```

   Script cập nhật 30 sản phẩm ghim và tìm thêm 4 sản phẩm bán chạy (đánh giá
   ≥ 4.6 sao) cho mỗi loại quà. Sản phẩm hết hàng hoặc không còn trong chương
   trình affiliate sẽ tự bị bỏ.

**Tự cập nhật hằng ngày:** thêm `SHOPEE_APP_ID` và `SHOPEE_APP_SECRET` vào
*Settings → Secrets and variables → Actions* của repo. Workflow
`.github/workflows/qua-tang-phu-nu.yml` sẽ chạy mỗi sáng 7h (giờ VN), cập nhật
giá và đăng trang lên GitHub Pages (bật *Settings → Pages → Source: GitHub Actions*).

### Cách 2 – Tạo link thủ công (chưa có Open API)

```bash
python3 tools/shopee_sync.py export-csv links.csv
```

Tải `links.csv` lên affiliate.shopee.vn → **Custom Link** (tạo hàng loạt), tải file
kết quả về rồi:

```bash
python3 tools/shopee_sync.py import-csv ket-qua.csv
```

Cách này chỉ gắn link, không lấy được giá; trang sẽ hiện "Xem giá trên Shopee".
Có thể điền tay `price` (số, đơn vị đồng) cho từng món trong `data/seed.json` rồi
chạy `python3 tools/shopee_sync.py build`.

## Thêm / sửa sản phẩm, loại quà

- Thêm sản phẩm ghim: thêm một mục vào `data/seed.json` (lấy `shopId`, `itemId`
  từ link `shopee.vn/...-i.<shopId>.<itemId>`), rồi chạy lại `api` hoặc `build`.
- Thêm loại quà: thêm một mục vào `categories` trong `data/catalog.js`
  (`keyword` là từ khoá tìm trên Shopee).

## Lưu ý

- Trang có dòng công khai link affiliate ở chân trang và dùng `rel="sponsored"`
  cho link sản phẩm, đúng khuyến nghị của Shopee/Google.
- Giá trên Shopee đổi liên tục; trang ghi thời điểm cập nhật giá ở chân trang.

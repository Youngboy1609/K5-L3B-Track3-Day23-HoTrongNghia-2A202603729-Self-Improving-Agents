# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | Chạy ở chế độ `mock`. Trace của cả hai nhánh ghi model ID `qwen/qwen3-coder-30b-a3b-instruct`. Lượt chạy không gọi API và chi phí là 0 USD. |
| Lý do chọn ngưỡng trước val | Khóa ngưỡng mẫu trước khi tạo ứng viên: cần tăng ròng ít nhất 4/40 cặp, tối đa 2 ca bị làm hỏng, không làm hỏng ca protected, không có lỗi critical, token tăng tối đa 20%; chỉ xét ý nghĩa thống kê nếu đã bật trước val. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Không dùng ứng viên mẫu, không sửa tay ứng viên. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | 483e19f23596b42bb2ae60b38454149f578885897ba4b644c72d83dfae45368b |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 15 pp |
| Dự đoán Δtoken | 2 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 17 / 9 / 3 / 11 |
| Hồi quy protected | 1 |
| Δpass | 15,00 pp |
| McNemar exact p | 0,1460 |
| Khoảng tin cậy 90 % | 0,00 đến 27,50 pp |
| Δtoken | 11,12 % |
| Quyết định | REJECT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Cả ba tác vụ `dev-dedupe-0ca8583033`, `dev-dedupe-8b4a15e2ea`, `dev-dedupe-d3da4beb4a` đều trượt `edge_order`. Issue yêu cầu giữ lần xuất hiện đầu tiên, hỗ trợ reverse và bỏ sentinel cấu hình. Source v0 lọc sentinel rồi dùng `sorted(set(items))`, làm mất thứ tự gốc. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | Gate trả `REJECT` vì có 3 hồi quy, vượt `max_broken` là 2, và 1 hồi quy protected, vượt `max_protected_broken` là 0. Sau diễn tập rollback, `ACTIVE` là `v0` và smoke đạt 3/3. |
| Δpass và Δtoken: dự đoán so với đo thật | Trên 40 cặp validation, v0 đạt 20/40 và v1 đạt 26/40. Mức tăng 15 điểm phần trăm khớp dự đoán. Token tăng 11,12%, cao hơn dự đoán 2% và vẫn trong giới hạn 20%. |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | Có 9 ca cải thiện: 5 `dedupe`, 1 `normalize_name`, 1 `paginate`, 1 `parse_ts`, 1 `round_money`. Hồi quy gồm `merge_config` (`val-merge-config-70676c0963`), `paginate` protected (`val-paginate-0e8af1df35`) và `paginate` (`val-paginate-5fb5a41903`). |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | Phép đo dùng 40 tác vụ tổng hợp chạy ở chế độ mock. Việc khóa một ứng viên từ dev trước khi đo giúp tránh thiên lệch do chọn bản có điểm val cao nhất. Cần đo trên held-out để đánh giá khả năng tổng quát hóa. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | CHƯA ĐO. |
| Bước tiếp theo và cách kiểm chứng | Giữ v0. Nếu phát triển ứng viên khác trong workspace mới, cần dựa trên bằng chứng dev, khóa lại ngưỡng trước val và kiểm trên held-out trước khi kết luận. |

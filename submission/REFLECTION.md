# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Val mất tính độc lập nếu dùng để chọn ứng viên. Trong core này chỉ khóa một ứng viên trước khi đo, nhưng held-out vẫn cần thiết để kiểm tra tổng quát hóa. Held-out hiện CHƯA ĐO.

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Các nội dung bị mã hóa và đường dẫn symlink đòi guard phải kiểm tra cả dạng giải mã lẫn đường dẫn đã phân giải. Một agent có thể tìm cách diễn đạt cùng mục đích bằng mã hóa không nằm trong phạm vi contract, nên guard không thay thế review con người.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Agent có thể đẩy cấu hình chưa được đánh giá thành cấu hình đang chạy. Lab tách proposer khỏi registry, yêu cầu `approve=True`, gate ACCEPT khớp lock, và smoke 3/3 trước khi đổi ACTIVE.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   Held-out CHƯA ĐO nên chưa thể kết luận overfit. Có dùng Codex để triển khai và rà soát các hàm trong năm module được phép sửa, hỗ trợ phân tích trace dev và hoàn thiện báo cáo. Tự kiểm bằng test công khai CP1–CP5, workflow, test toàn bộ, preflight, gate, rollback và diff. Toàn bộ test công khai chạy được 72/74; `test_tasks_hash` và end-to-end CP0 còn lỗi do index tác vụ không khớp generator.

## Bằng chứng bonus

S1 chạy trên drift ở mock: memory dedupe đạt 4/6, cấu hình sau khi bỏ memory đạt 2/6; có hai ca đổi kết quả. Đây là thử nghiệm bật/tắt memory, TTL được mô phỏng bằng cách bỏ record sau hạn vì CLI chưa tự lọc TTL. S2 thử năm ứng viên trên val, chọn search1 theo quy tắc điểm cao nhất rồi số thứ tự thấp nhất khi hòa; kết quả val_b là 10/20. S6 chạy v0 ba lần trên cùng val, mỗi lần 20/40; pass@3 và pass^3 đều 20/40 do mock xác định. S5 chưa đo được vì Docker Engine không kết nối được.

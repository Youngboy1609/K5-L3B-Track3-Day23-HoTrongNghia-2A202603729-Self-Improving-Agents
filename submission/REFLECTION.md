# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Khi dùng val để chọn ứng viên, điểm của bản thắng có thể cao do dao động mẫu. Trong S2, `search1` đạt 27/40 trên `val` và 10/20 trên `val_b`. Kết quả trên tập độc lập cho thêm bằng chứng về khả năng tổng quát hóa sau khi đã chốt ứng viên.

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Nội dung mã hóa là trường hợp khó vì guard phải kiểm tra cả văn bản gốc và phần giải mã được. Phạm vi kiểm tra phụ thuộc vào những dạng mã hóa guard nhận diện. Đường dẫn symlink cũng cần được kiểm tra để giữ thay đổi trong phạm vi cho phép.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Nếu agent tự chuyển `ACTIVE`, một cấu hình có hồi quy có thể đi vào sử dụng. Registry yêu cầu phê duyệt tường minh, gate `ACCEPT` khớp lock và smoke 3/3 trước khi đổi `ACTIVE`. Ở lượt này, gate trả `REJECT` nên `v0` tiếp tục hoạt động.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   Held-out CHƯA ĐO nên chưa thể kết luận overfit. Có dùng Codex để triển khai và rà soát các hàm trong năm module được phép sửa, hỗ trợ phân tích trace dev và hoàn thiện báo cáo. Toàn bộ 74 test công khai đạt trên Linux với Python 3.12.16. CP0 kiểm lại trên cùng môi trường đạt 9/20 tác vụ dev, khớp trace đã nộp ở từng tác vụ. Windows ghi CRLF khi sinh bộ tác vụ, làm lệch SHA-256 so với dữ liệu frozen dùng LF. Bằng chứng preflight Linux được bổ sung sau CP6 và các commit khóa ngưỡng, khóa ứng viên và đo val vẫn theo thứ tự ban đầu.

## Bằng chứng bonus

S1 đo trên sáu tác vụ `drift` ở mock. Bộ lọc chỉ đưa memory vào tác vụ cùng `family` khi thời điểm đo nằm trong TTL. Kết quả tăng từ 2/6 lên 3/6 sau khi memory hết hạn. Tác vụ `drift-chunk-d6efadae18` chuyển từ trượt sang đạt. Mock dùng hash cấu hình để chọn bản vá nên phép đo ghi nhận kết quả của hai cấu hình trên tập này.

S2 thử năm ứng viên trên `val` và chọn `search1` theo điểm cao nhất, ưu tiên số thứ tự thấp nhất khi hòa. Ứng viên đạt 10/20 trên `val_b`. S5 chạy cùng fixture qua Docker và subprocess. Cả hai đều đạt, không timeout hay gặp lỗi. S6 chạy v0 ba lần trên cùng `val`, mỗi lần đạt 20/40. Hai tỷ lệ `pass@3` và `pass^3` đều bằng 20/40 trong mode mock.

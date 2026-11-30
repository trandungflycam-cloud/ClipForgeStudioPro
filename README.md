# ClipForge Studio Pro 1.5 — Không gian hậu kỳ
Bản thử nghiệm cập nhật UI từ 1.4. Lấy cảm hứng từ cách phân trang của DaVinci Resolve, giữ tên và icon ClipForge, không dùng mã nguồn/nhãn hiệu của Blackmagic.

## Giao diện
- Media: thư viện, nguồn phát độc lập, ẩn timeline để duyệt tệp. Nhấp đúp phát nguồn; nút Thêm vào timeline hoặc kéo thả trên Edit/Cut để chèn.
- Cut: tổng quan toàn bộ timeline (đọc, nhấp/kéo để tua) ở trên timeline chi tiết có thể chỉnh sửa; không phải hai timeline chỉnh sửa độc lập. Bảng thuộc tính mặc định ẩn.
- Edit (mặc định): Media Pool bên trái, hai viewer Source và Timeline, bảng thuộc tính bên phải, timeline dưới. Source phát tệp riêng biệt; Timeline vẫn xem clip nguồn hoặc video preview đã dựng. Các nút Thư viện, Hai màn hình, Thuộc tính cho phép ẩn/hiện bảng. Kéo vách ngăn để thay đổi kích thước.
- Fusion: các công cụ mặt nạ, chroma key, tracking, keyframe, nội suy; bảng dưới. Chưa có đồ thị node/3D.
- Color: ba bánh xe RGB độc lập vùng tối/trung gian/sáng, đường cong RGB, gamma, scope tĩnh. Chọn clip, điều chỉnh và nhấn Áp dụng; dựng lại preview để xem. Các nhãn Lift/Gamma/Gain mô tả vùng ảnh chứ không phải thuật toán màu độc quyền.
- Fairlight: mixer 4 rãnh và công cụ EQ, ducking, chuẩn hóa âm lượng, bộ lọc tiếng ồn. Không có meter thời gian thực.
- Deliver: cấu hình xuất riêng bên trái (độ phân giải, FPS, chất lượng, encoder); xuất MP4, đoạn chọn, nhiều tỷ lệ. Nút Thiết lập xuất phim mở trang Deliver.
- AI Studio: công cụ AI đã có từ 1.4; thư viện/model local tùy chọn, AI online cần Internet/API key. Xem README_1.3.md và README_1.4.md.

## Kiểm tra
- Tất cả file Python đã qua py_compile; test_ui_media.py thành công (5 thumbnail, peak âm thanh).
- So sánh AST xác nhận ExportThread và SubtitleThread không thay đổi so với 1.4; advanced.py, local_tools.py, ui_media.py giữ nguyên byte. Không tuyên bố đã kiểm tra lại kết xuất mọi hiệu ứng.
- Không có PySide6 tại môi trường xây dựng; chưa chạy giao diện và chưa tạo EXE Windows. GitHub Actions chạy test UI 8 trang, player nguồn, ẩn hiện bảng, RGB, mixer và render trước khi đóng gói. Khi test UI chạy thành công, mục Artifacts có thêm ClipForgeStudioPro-UI-Screenshots (ảnh chụp widget thực tế trên runner, không phải mô phỏng; hình video có thể đen do offscreen).
- Không có preview GPU realtime, hệ thống node, 3D hay đủ các công cụ thương mại Resolve. Giữ định dạng dự án cũ, nên sao lưu trước khi mở.

## Đóng gói
Xem GITHUB_UPLOAD.md. Tên dự kiến ClipForgeStudioPro_Setup_1.5.exe. Test trên một máy Windows trước khi cài nhiều máy.

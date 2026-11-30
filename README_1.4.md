# ClipForge Studio Pro 1.4 – Giao diện chuyên nghiệp (bản thử nghiệm)
Nâng cấp trực tiếp từ 1.3; giữ bộ render, cấu trúc dự án và biểu tượng hiện có. Giao diện tiếng Việt, bố cục nền tối. Không sử dụng mã hay thương hiệu độc quyền của CapCut/Adobe/DaVinci.

## Sử dụng giao diện
- Hàng điều hướng: Dựng phim, Màu sắc, Kỹ xảo, Âm thanh, AI Studio, Xuất phim. Các nút chuyển tab bên trái/phải; timeline và preview chung được giữ nguyên. Kéo vách ngăn để thay đổi kích thước bảng.
- Dựng phim: nhập video, ảnh, âm thanh; kéo xuống timeline. Hình thu nhỏ được lấy tại 5 thời điểm trên nguồn video trong worker nền; khi zoom/cắt, chọn hình mẫu gần thời gian nguồn nhất (không phải mỗi frame). Sóng âm đo peak mono 0,1 giây từ 30 phút đầu của nguồn, không phải sóng âm sau hiệu ứng. Nếu tệp không có âm thanh, không vẽ sóng giả. Tệp ảnh dùng hình thu nhỏ ảnh. Cache chỉ tồn tại trong phiên. Phân tích có timeout, có thể thiếu mẫu với media lỗi/chậm.
- Hiệu ứng: vào tab Hiệu ứng ở trái, kéo một thẻ màu lên clip hoặc chọn clip rồi nhấp đúp. Thẻ dùng hình minh họa tông màu, không phải ảnh xem trước hiệu ứng thật trên video. Kết quả áp dụng qua bộ lọc FFmpeg của bản 1.3, có nhãn FX trên clip. Bấm Dựng bản xem trước để xem kết quả.
- Màu sắc: chọn clip video/ảnh; chọn kênh Tổng/R/G/B; nhấp để thêm điểm, kéo điểm, chuột phải để xóa điểm nội bộ. Đồ thị hiển thị các đoạn nối điều khiển (FFmpeg curves nội suy khi render). Chọn vùng tối/trung/sáng, kéo bánh xe để thay đổi cân bằng RGB; điều chỉnh gamma; bấm Áp dụng chỉnh màu. Đo màu sử dụng scope tĩnh của phiên bản 1.3. Các giá trị chưa áp dụng có thể mất khi đổi clip.
- Âm thanh: mixer 4 fader; điều chỉnh gain 0–300%, bật giảm nhạc khi có giọng và chuẩn hóa -16 LUFS. Nhấn Áp dụng mixer; chọn vai trò Giọng nói/Nhạc nền trong EQ/âm thanh từng clip để ducking có tác dụng. Mixer không phải bộ đo âm realtime.
- Kỹ xảo, AI, Xuất phim: nhóm nút dẫn tới chức năng hiện có. Các tùy chọn nâng cao vẫn dùng hộp thoại ở một số nơi.
- Các chức năng AI local cần môi trường Python/thư viện/model riêng theo README_1.3.md. AI online cần API key và Internet. Chưa có preview GPU realtime; sau chỉnh sửa cần dựng preview tạm. Chưa có 3D/Fusion node editor, không có đầy đủ tính năng của phần mềm thương mại.

## Kiểm thử bản 1.4
- `python -m py_compile *.py`: thành công.
- `python test_ui_media.py`: thành công, trích 5 ảnh PNG khác nhau và peak từ video tổng hợp có âm thanh.
- `test_render.py` và `test_advanced.py`: chạy thành công lớp ExportThread thực tế trên Linux (tách AST, thay khai báo Qt bằng stub do môi trường không có PySide6); xác nhận chroma key, mask, keyframe, bộ lọc màu, âm thanh, scopes và nội suy.
- `test_ui.py`: bổ sung kiểm tra chuyển workspace, hiệu ứng, đường cong, mixer, render widget. Chưa chạy được vì PySide6 không có trong môi trường và không cài được. GitHub Actions sẽ chạy các bài test này cùng smoke test nguồn/EXE trước khi upload artifact.
- Chưa build hay kiểm tra EXE Windows tại đây. Bộ cài dự kiến `ClipForgeStudioPro_Setup_1.4.exe`. Kiểm tra trên một máy trước khi triển khai rộng; sao lưu project và tệp nguồn.

## Cập nhật GitHub
Xem GITHUB_UPLOAD.md. Cập nhật toàn bộ file gốc và workflow cùng phiên bản; đặc biệt cần main.py, studio_ui.py, ui_media.py, advanced.py, local_tools.py và hai bài test UI mới. Không upload nguyên ZIP. Giữ icon đúng thư mục assets.

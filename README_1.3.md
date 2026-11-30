# ClipForge Studio Pro 1.3 – Advanced Studio (tiếng Việt)
Bản phát triển thử nghiệm, nâng cấp từ 1.2, lấy cảm hứng từ CapCut, Adobe và các trang Color / Fusion / Fairlight / Deliver của DaVinci Resolve. Không dùng mã nguồn, AI hay plugin độc quyền của các hãng này.

## Sử dụng công cụ mới
Chọn clip trên timeline trước khi mở menu. Sau khi áp dụng, bấm **Dựng bản xem trước** để xem hiệu ứng tổng hợp; vẫn là render tạm, không phải GPU preview realtime.
- **Color:** đường cong master/R/G/B (điểm `0/0 0.5/0.65 1/1`, nhập theo x tăng dần, x/y 0–1), gamma, cân bằng RGB riêng vùng tối/trung/sáng. Không phải bánh xe màu đồ họa. Scopes Histogram, Waveform, RGB Parade, Vectorscope: ảnh đo một khung hình nguồn tại vị trí đầu phát, có chỉnh màu cơ bản và curve; không đo LUT, compositing hay toàn timeline theo thời gian thực.
- **Fusion:** mặt nạ chữ nhật/ellipse, vị trí/kích thước phần trăm, đảo và mềm biên; nhiều keyframe X/Y (mỗi dòng `giây,X%,Y%`, thời gian tính từ đầu clip, tối đa 100 điểm), tuyến tính hoặc ease từng đoạn. Tách phông xanh từ 1.2; chống rung nhẹ deshake, hạt phim và nội suy quang học FFmpeg (CPU chậm, không phải Speed Warp AI). Không có Fusion node editor, camera 3D hay keyframe mọi thuộc tính.
- **Fairlight:** EQ 3 dải, pan stereo, de-esser, giảm ù 50/60Hz, echo; giữ giảm nhiễu và compressor cũ. Mixer 4 rãnh và tự hạ nhạc nền: chọn vai trò Giọng nói / Nhạc nền cho clip tại menu Fairlight, sau đó bật tự động giảm nhạc trong Mixer. Cài đặt mixer được lưu dự án. Loudness mục tiêu -16 LUFS một lượt, không chứng nhận chuẩn phát sóng. Không có mixer realtime, phổ âm thanh tương tác hay tách giọng hát.
- **Chỉnh sửa:** tìm điểm đổi cảnh và chia clip sau khi xác nhận (ngưỡng scene detection, không phải AI); liên kết lại tệp nguồn khi di chuyển hoặc sử dụng proxy. Dùng tìm cảnh trước khi áp hiệu ứng hoặc keyframe. Dồn khoảng trống cùng rãnh, đảo ngược, tách âm thanh từ bản 1.2 vẫn có.
- **Deliver:** xuất riêng clip và hàng đợi nhiều tỷ lệ MP4; tạo proxy 540p độc lập. Không tự chuyển proxy/bản gốc: nhập proxy để dựng hoặc liên kết lại, nhớ liên kết lại bản gốc khi xuất chất lượng cao. Không có multicam hoặc HDR quản lý màu chuyên nghiệp.
- **AI:** phụ đề Faster Whisper và trợ lý online từ bản trước; công cụ mới theo dõi mẫu OpenCV và tách nền rembg CPU (tùy chọn, xem dưới). Không có mô hình độc quyền Resolve, AI giọng nói hay Magic Mask ngang cấp thương mại.

## Vision local tùy chọn (không nằm trong bộ cài mặc định)
Cài Python 3.11 64-bit riêng trên máy muốn dùng tính năng. Mở CMD tại thư mục giải nén:
```
py -3.11 -m venv vision-env
vision-env\Scripts\python.exe -m pip install -r requirements-vision.txt
```
Trong menu Fusion, chọn AI xóa nền hoặc Theo dõi mẫu hình ảnh. Khi hỏi Python, nhập đường dẫn đầy đủ tới `vision-env\Scripts\python.exe`. Tracking: chọn video tham chiếu không reverse, tốc độ 1x; tạo clip phủ video/ảnh có cùng thời gian bắt đầu và chọn nó trong hộp thoại. ROI là X,Y,Rộng,Cao (%) trên khung nguồn, tính từ góc trái. Chọn vùng có họa tiết, không bị che; thuật toán template matching không nhận diện ngữ nghĩa, không tự đổi kích thước, không hiệu chỉnh xoay/chuyển động camera. Vị trí clip phủ là tương đối từ vị trí ban đầu; cần căn chỉnh thủ công. Đã thử tracker với video tổng hợp dịch chuyển trên Linux; chưa thử giao diện Windows.
AI xóa nền: xử lý toàn bộ tệp nguồn ở cạnh dài tối đa 720 px, tạo MOV qtrle alpha riêng và nhập thư viện. U2NetP tải lần đầu qua Internet, sau đó dùng cache local. Xử lý từng frame có thể nhấp nháy, chậm và tốn dung lượng; dùng clip ngắn, cùng tỷ lệ khung khi ghép. Chưa thử model rembg thực tế trong môi trường hiện tại; không cam kết chất lượng. Không upload nội dung lên dịch vụ AI. Video tốc độ khung hình biến đổi có thể lệch âm thanh; thử với CFR trước. Phụ đề AI local cũ cần môi trường Faster Whisper phù hợp (không được tích hợp trong bản EXE mặc định).

## Kiểm thử
- Python compile: main.py, advanced.py, local_tools.py và test_advanced.py.
- Trên Linux, chạy lớp ExportThread thực tế (tách AST và thay khai báo Qt QThread/Signal vì không có PySide6): bài 1.2 LUT/chroma key, bài 1.3 đường cong, mask ellipse, keyframe 3 điểm, âm thanh stereo EQ/pan/de-esser/ducking, 4 scopes, chống rung/hạt phim/nội suy. Xác nhận điểm ảnh mask và chuyển động. Đã chạy tracker OpenCV trên video tổng hợp.
- GitHub Actions có kiểm tra khởi động nguồn, render, khởi động EXE, đóng gói installer và portable. Chưa thực thi workflow Windows từ đây. Chưa test thao tác GUI, render 4K/GPU, scene detection hoặc proxy qua GUI, tích hợp rembg. Chưa có EXE sẵn. Sao lưu dự án và media nguồn. Tính năng mới dùng CPU; GPU chỉ là lựa chọn encoder cũ.

## GitHub
Xem GITHUB_UPLOAD.md. Bộ cài dự kiến `ClipForgeStudioPro_Setup_1.3.exe`. Bộ cài chưa ký số; chỉ triển khai rộng khi đã kiểm tra ổn định.

Nguồn tham khảo: https://www.blackmagicdesign.com/products/davinciresolve (Color / Fusion / Fairlight / Deliver), https://www.blackmagicdesign.com/products/davinciresolve/edit .

# Game Translator VI

Phần mềm dịch chữ trên màn hình game tiếng Anh sang tiếng Việt theo thời gian thực.

**Luồng xử lý:** Chụp vùng màn hình → phát hiện chữ mới → OCR (RapidOCR) → dịch bằng Gemini của Google (streaming, có ngữ cảnh) → hiển thị khung dịch nổi trên game.

## Tính năng
- Tự phát hiện khi chữ thay đổi và chờ chữ đứng yên mới dịch (chống hiệu ứng chữ chạy)
- Dịch có ngữ cảnh hội thoại, bảng thuật ngữ riêng cho từng game
- Hiển thị bản dịch dần dần ngay khi có kết quả
- Bộ nhớ đệm: câu đã dịch hiện lại tức thì

## Yêu cầu
- Windows 10/11, Python 3.10+
- API key Gemini (https://aistudio.google.com/apikey)
- Game chạy ở chế độ Windowed hoặc Borderless

## Cài đặt
```powershell
pip install -r requirements.txt
copy .env.example .env
```
Mở file `.env` và điền API key Gemini vào dòng `GEMINI_API_KEY=...`.

## Sử dụng
```powershell
# Cấu hình mặc định
python main.py

# Cấu hình riêng cho một game
python main.py --profile profiles/example.json

# Silver Palace
python main.py --profile profiles/silver_palace.json
```
Mỗi game nên có một file profile riêng trong `profiles/`, chứa bối cảnh game (`game_context`), bảng thuật ngữ (`glossary`) và các tham số cần chỉnh (VD: `stable_ms`, `upscale`). Xem mẫu ở `profiles/example.json`. Có sẵn `profiles/silver_palace.json` cho game Silver Palace, soạn từ thông tin trên trang chủ chính thức của game.

Model mặc định là `gemini-4-hydrogen` với `thinking_level` = `low`: model nhanh, dùng được với gói miễn phí, hợp với dịch thời gian thực. Muốn dịch kỹ hơn (chậm hơn) thì tăng `thinking_level` lên `medium` hoặc `high` trong profile. `gemini-4-neon` và `gemini-4-carbon` cần bật thanh toán (gói trả phí) trên Google AI Studio; Carbon là model suy luận sâu nên quá chậm cho dịch thời gian thực.

Khi máy chủ Gemini quá tải (503), hết hạn mức (429) hoặc im lặng quá `timeout_s` giây (mặc định 15), khung dịch sẽ báo lỗi; nhấn F9 để thử lại.

Bộ nhớ đệm tra gần đúng: câu OCR giống câu đã dịch từ `cache_match` trở lên (mặc định 0.9 = 90%) sẽ dùng lại bản dịch cũ, nên OCR đọc lệch vài ký tự vẫn không phải gọi lại API. Câu ngắn và câu khác con số chỉ khớp chính xác. Đặt `cache_match` = 1.0 để tắt tra gần đúng. Bộ nhớ đệm bản dịch của từng game được lưu riêng trong thư mục `cache/`, đặt tên theo file profile (VD: `profiles/example.json` → `cache/example.json`).

| Phím | Chức năng |
|---|---|
| F8 | Chọn vùng hội thoại |
| F9 | Dịch lại ngay (bỏ qua bộ nhớ đệm) |
| F10 | Tạm dừng / tiếp tục tự động dịch |
| Chuột phải vào khung dịch | Thoát |

## Cấu trúc mã
| File | Vai trò |
|---|---|
| `main.py` | Điểm khởi chạy: đọc `.env`, tham số dòng lệnh, kiểm tra API key, bật DPI awareness |
| `game_translator/config.py` | Lớp `Config`: giá trị mặc định và nạp profile JSON |
| `game_translator/capture.py` | Chụp màn hình (`mss`), luồng theo dõi vùng chọn và phát hiện chữ đứng yên |
| `game_translator/ocr.py` | Nhận dạng chữ bằng RapidOCR |
| `game_translator/translator.py` | Dịch bằng Gemini (streaming, ngữ cảnh hội thoại, thuật ngữ) và bộ nhớ đệm |
| `game_translator/overlay.py` | Khung dịch nổi và màn hình chọn vùng (tkinter) |
| `game_translator/app.py` | Điều phối: phím tắt, hàng đợi sự kiện, nối các module với nhau |

## Lộ trình
- [x] Tách mã thành các module (capture, ocr, translator, ui)
- [x] File cấu hình riêng cho từng game (ngữ cảnh + thuật ngữ)
- [ ] Giao diện cài đặt
- [ ] Đóng gói thành file .exe

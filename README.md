# Game Translator VI

Phần mềm dịch chữ trên màn hình game tiếng Anh sang tiếng Việt theo thời gian thực.

**Luồng xử lý:** Chụp vùng màn hình → phát hiện chữ mới → OCR (RapidOCR) → dịch bằng Gemini của Google (streaming, có ngữ cảnh) → hiển thị khung dịch nổi trên game.

## Tính năng
- Tự phát hiện khi chữ thay đổi và chờ chữ đứng yên mới dịch (chống hiệu ứng chữ chạy)
- Dịch có ngữ cảnh hội thoại, bảng thuật ngữ riêng cho từng game
- Hiển thị bản dịch dần dần ngay khi có kết quả
- Bộ nhớ đệm: câu đã dịch hiện lại tức thì, kể cả khi OCR đọc lệch vài ký tự
- Cửa sổ cài đặt: chọn profile, nhập API key, sửa bối cảnh game, thuật ngữ và tham số mà không cần mở file JSON
- Bảng cài đặt overlay (F7): chỉnh ngay trên màn hình game, áp dụng tức thì

## Yêu cầu
- Windows 10/11
- API key Gemini (https://aistudio.google.com/apikey)
- Game chạy ở chế độ Windowed hoặc Borderless
- Python 3.10+ (chỉ cần khi chạy từ mã nguồn; bản đóng gói `.exe` không cần)

## Dùng bản đóng gói (không cần cài Python)
1. Giải nén `GameTranslatorVI-<phiên bản>.zip` vào một thư mục bất kỳ (VD: `D:\GameTranslatorVI`).
2. Chạy `GameTranslatorVI.exe`. Lần đầu, cửa sổ cài đặt hiện ra: nhập API key Gemini, chọn profile, bấm **Bắt đầu dịch**.
3. `.env` (API key), `cache/` (bộ nhớ đệm bản dịch) và `game_translator.log` (nhật ký, xem khi có lỗi) được tạo cạnh file `.exe`; thư mục `profiles/` cũng nằm ở đó.

Lưu ý:
- Windows SmartScreen có thể cảnh báo vì file `.exe` chưa được ký số: chọn **More info → Run anyway**.
- Nếu game chạy bằng quyền Administrator (VD: Silver Palace), phím tắt (F7–F10, Ctrl+F10) chỉ nhận được khi chương trình cũng chạy bằng quyền Administrator (chuột phải `GameTranslatorVI.exe` → Run as administrator). Khi chưa có quyền, vẫn dùng được menu chuột phải trên khung dịch.
- Không thoát được bằng Ctrl+F10 hay menu chuột phải: mở Task Manager (Ctrl+Shift+Esc), chuột phải **GameTranslatorVI** → **End task**. Bản dịch đã xong vẫn được giữ trong bộ nhớ đệm.
- Khi chia sẻ cho người khác, chỉ gửi file `.zip` do `build.py` tạo ra; đừng nén lại thư mục đã chạy trên máy mình vì nó có `.env` chứa API key.

## Cài đặt từ mã nguồn
```powershell
pip install -r requirements.txt
```
API key có thể nhập ngay trong cửa sổ cài đặt khi chạy lần đầu, chương trình sẽ tự lưu vào file `.env`. Muốn điền tay thì chép `.env.example` thành `.env` rồi điền vào dòng `GEMINI_API_KEY=...`.

## Sử dụng
Với bản đóng gói, thay `python main.py` bằng `GameTranslatorVI.exe` (tham số giống hệt).
```powershell
# Mở cửa sổ cài đặt: chọn profile, chỉnh thông số rồi bấm "Bắt đầu dịch"
python main.py

# Chạy thẳng với một profile, bỏ qua cửa sổ cài đặt
python main.py --profile profiles/silver_palace.json
```
Lần sau mở `python main.py`, cửa sổ cài đặt tự chọn sẵn profile đã dùng lần trước. Nếu chưa có API key thì cửa sổ cài đặt luôn hiện ra, kể cả khi có `--profile`.

Sau khi bắt đầu, nhấn **F8** rồi kéo chuột quanh khung hội thoại của game. Từ đó chương trình tự dịch mỗi khi chữ trong vùng đó thay đổi. Khung dịch tự đặt ngay phía trên hoặc phía dưới vùng chọn (bên nào còn chỗ trên màn hình), không che khung thoại.

| Phím | Chức năng |
|---|---|
| F7 | Mở / đóng bảng cài đặt overlay |
| F8 | Chọn vùng hội thoại (kéo chuột, Esc để huỷ) |
| F9 | Dịch lại ngay (bỏ qua bộ nhớ đệm) |
| F10 | Tạm dừng / tiếp tục tự động dịch |
| Ctrl+F10 | Thoát chương trình |
| Kéo chuột trái vào khung dịch | Di chuyển khung dịch |
| Chuột phải vào khung dịch | Mở menu: cài đặt, chọn vùng, dịch lại, tạm dừng, thoát |

## Cửa sổ cài đặt
| Thẻ | Nội dung |
|---|---|
| Game | Bối cảnh game (thể loại, nhân vật, giới tính, cách xưng hô, giọng văn) và bảng thuật ngữ, mỗi dòng một cặp `Tiếng Anh = Tiếng Việt` |
| Dịch | API key, model, mức suy nghĩ, số câu ngữ cảnh, thời gian chờ, độ giống để dùng lại bộ nhớ đệm |
| Nhận dạng chữ | Thời gian chờ chữ đứng yên, độ nhạy, độ tin cậy OCR, phóng to ảnh khi chữ nhỏ |
| Hiển thị | Phông chữ, cỡ chữ, độ đậm của khung dịch |

- **Lưu**: ghi vào file profile đang chọn. **Lưu thành profile mới...**: tạo file mới trong `profiles/` cho một game khác; mỗi profile có bộ nhớ đệm riêng.
- Chuyển profile hoặc đóng cửa sổ khi còn thay đổi chưa lưu thì chương trình sẽ hỏi có lưu không.

### Bảng cài đặt overlay khi đang chơi
Nhấn **F7** (hoặc chuột phải vào khung dịch → Cài đặt) để mở bảng cài đặt dạng overlay: nền tối, không viền, nổi trên game, cùng các thẻ như cửa sổ khởi động. Nhấn F7 lần nữa hoặc Esc để đóng; kéo thanh tiêu đề để di chuyển.
- **Áp dụng**: dùng thay đổi ngay, chưa ghi vào file. **Lưu**: vừa áp dụng vừa ghi vào file profile đang chạy.
- Câu hỏi (lưu thay đổi, tên profile mới) và báo lỗi hiện ngay trong bảng, không bật hộp thoại Windows. Esc huỷ câu hỏi đang hiện.
- Khi gõ chữ vào bảng, game tạm mất focus; đóng bảng rồi bấm vào game để chơi tiếp.
- Overlay chỉ hiện được khi game chạy ở chế độ Windowed hoặc Borderless.
- Muốn đổi sang profile khác thì thoát rồi mở lại chương trình, vì mỗi profile dùng bộ nhớ đệm riêng.

## Profile cho từng game
Mỗi game nên có một file profile riêng trong `profiles/`, chứa bối cảnh game (`game_context`), bảng thuật ngữ (`glossary`) và các tham số cần chỉnh. Có thể tạo bằng cửa sổ cài đặt hoặc sửa tay file JSON; xem mẫu ở `profiles/example.json`. Khi lưu từ cửa sổ cài đặt, các khoá đã có trong file được giữ nguyên, khoá mới chỉ được thêm khi khác giá trị mặc định.

Có sẵn `profiles/silver_palace.json` cho game Silver Palace, soạn từ thông tin trên trang chủ chính thức của game. Profile này dùng `gemini-3.5-flash-lite` với mức suy nghĩ `minimal` để dịch nhanh, và ghi rõ nhân vật chính (Thám tử) là nữ để bản dịch xưng hô đúng.

## Chọn model
Khi profile không ghi model, chương trình dùng `gemini-4-hydrogen` với mức suy nghĩ `low`: model nhanh, dùng được với gói miễn phí, hợp với dịch thời gian thực. `gemini-3.5-flash-lite` cũng là lựa chọn nhanh. Muốn dịch kỹ hơn (chậm hơn) thì tăng mức suy nghĩ lên `medium` hoặc `high`. `gemini-4-neon` và `gemini-4-carbon` cần bật thanh toán (gói trả phí) trên Google AI Studio; Carbon là model suy luận sâu nên quá chậm cho dịch thời gian thực.

## Xử lý lỗi và bộ nhớ đệm
Khi máy chủ Gemini quá tải (503), hết hạn mức (429) hoặc im lặng quá `timeout_s` giây (mặc định 15), khung dịch sẽ báo lỗi; nhấn F9 để thử lại.

Bộ nhớ đệm tra gần đúng: câu OCR giống câu đã dịch từ `cache_match` trở lên (mặc định 0.9 = 90%) sẽ dùng lại bản dịch cũ, nên OCR đọc lệch vài ký tự vẫn không phải gọi lại API. Câu ngắn và câu khác con số chỉ khớp chính xác. Đặt `cache_match` = 1.0 để tắt tra gần đúng. Bộ nhớ đệm bản dịch của từng game được lưu riêng trong thư mục `cache/`, đặt tên theo file profile (VD: `profiles/example.json` → `cache/example.json`).

## Đóng gói thành file .exe
```powershell
pip install pyinstaller
python build.py
```
Kết quả nằm trong `dist/`: thư mục `GameTranslatorVI/` (chạy `GameTranslatorVI.exe`) và file nén `GameTranslatorVI-<phiên bản>.zip` để chia sẻ (khoảng 120 MB). `build.py`:
- đóng gói dạng thư mục (`--onedir`), khởi động nhanh hơn dạng một file vì không phải giải nén mỗi lần chạy;
- không hiện cửa sổ console; thông báo và lỗi ghi vào `game_translator.log`, lỗi khi khởi động hiện hộp thông báo;
- kèm mô hình OCR của RapidOCR, nên máy chạy không cần tải gì thêm;
- loại các thư viện không dùng (PyTorch, matplotlib, pandas, PyQt...) và DLL video của OpenCV để giảm dung lượng;
- chép `profiles/`, `README.md`, `.env.example` vào cạnh file `.exe`, và dừng với báo lỗi nếu lỡ có `.env` hoặc `cache/` trong bản đóng gói.

## Cấu trúc mã
| File | Vai trò |
|---|---|
| `main.py` | Điểm khởi chạy: đọc `.env`, tham số dòng lệnh, bật DPI awareness, mở cửa sổ cài đặt khi cần, ghi log và báo lỗi khi khởi động |
| `build.py` | Đóng gói thành thư mục `.exe` và file `.zip` bằng PyInstaller |
| `game_translator/paths.py` | Thư mục chương trình (nơi đặt `.env`, `profiles/`, `cache/`), đúng cả khi chạy từ `.exe` |
| `game_translator/config.py` | Lớp `Config`: giá trị mặc định, nạp và lưu profile JSON |
| `game_translator/settings.py` | Cài đặt: cửa sổ khi khởi động, bảng overlay khi đang chạy; lưu API key vào `.env` |
| `game_translator/capture.py` | Chụp màn hình (`mss`), luồng theo dõi vùng chọn và phát hiện chữ đứng yên |
| `game_translator/ocr.py` | Nhận dạng chữ bằng RapidOCR |
| `game_translator/translator.py` | Dịch bằng Gemini (streaming, ngữ cảnh hội thoại, thuật ngữ) và bộ nhớ đệm |
| `game_translator/overlay.py` | Khung dịch nổi, menu chuột phải và màn hình chọn vùng (tkinter) |
| `game_translator/app.py` | Điều phối: phím tắt, hàng đợi sự kiện, áp dụng cài đặt mới, nối các module với nhau |

## Lộ trình
- [x] Tách mã thành các module (capture, ocr, translator, ui)
- [x] File cấu hình riêng cho từng game (ngữ cảnh + thuật ngữ)
- [x] Giao diện cài đặt
- [x] Đóng gói thành file .exe

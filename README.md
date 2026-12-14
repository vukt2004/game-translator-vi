# Game Translator VI

Phần mềm dịch chữ trên màn hình game tiếng Anh sang tiếng Việt theo thời gian thực.

**Luồng xử lý:** Chụp vùng màn hình → phát hiện chữ mới → OCR (RapidOCR) → dịch bằng Claude (streaming, có ngữ cảnh) → hiển thị khung dịch nổi trên game.

## Tính năng
- Tự phát hiện khi chữ thay đổi và chờ chữ đứng yên mới dịch (chống hiệu ứng chữ chạy)
- Dịch có ngữ cảnh hội thoại, bảng thuật ngữ riêng cho từng game
- Hiển thị bản dịch dần dần ngay khi có kết quả
- Bộ nhớ đệm: câu đã dịch hiện lại tức thì

## Yêu cầu
- Windows 10/11, Python 3.10+
- API key Claude (https://console.anthropic.com)
- Game chạy ở chế độ Windowed hoặc Borderless

## Cài đặt
```bash
pip install -r requirements.txt
setx ANTHROPIC_API_KEY "sk-ant-..."
```
Mở lại cửa sổ dòng lệnh sau khi đặt key.

## Sử dụng
```bash
python game_translator.py
```
| Phím | Chức năng |
|---|---|
| F8 | Chọn vùng hội thoại |
| F9 | Dịch lại ngay (bỏ qua bộ nhớ đệm) |
| F10 | Tạm dừng / tiếp tục tự động dịch |
| Chuột phải vào khung dịch | Thoát |

## Lộ trình
- [ ] Tách mã thành các module (capture, ocr, translator, ui)
- [ ] File cấu hình riêng cho từng game (ngữ cảnh + thuật ngữ)
- [ ] Giao diện cài đặt
- [ ] Đóng gói thành file .exe
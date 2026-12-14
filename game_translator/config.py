"""Cấu hình chương trình, có thể nạp từ file profile JSON của từng game."""
import json
from dataclasses import dataclass, field, fields
from pathlib import Path


@dataclass
class Config:
    game_context: str = "Game tiếng Anh. Lời thoại tự nhiên, đời thường."
    glossary: dict = field(default_factory=dict)  # tiếng Anh -> cách dịch cố định
    # gemini-4-hydrogen: nhanh, dùng được với gói miễn phí -> hợp với dịch thời gian thực.
    # gemini-4-neon (kỹ hơn, chậm hơn) và gemini-4-carbon (suy luận sâu, chậm) cần gói trả phí.
    model: str = "gemini-4-hydrogen"
    thinking_level: str = "low"      # mức "suy nghĩ" của Gemini: low (nhanh) ... high (kỹ, chậm)
    context_lines: int = 4           # số câu trước gửi kèm để giữ mạch hội thoại
    cache_file: str = "cache/default.json"
    cache_match: float = 0.9         # câu OCR giống câu trong bộ nhớ đệm >= 90% thì dùng lại bản dịch (1.0 = chỉ khớp chính xác)
    timeout_s: float = 15.0          # Gemini im lặng quá lâu thì báo lỗi (SDK thử lại 1 lần -> chờ tối đa ~2 lần)
    poll_ms: int = 100               # tần suất kiểm tra màn hình
    stable_ms: int = 250             # chữ đứng yên bao lâu thì mới OCR (chống chữ chạy)
    diff_threshold: float = 2.0      # độ nhạy phát hiện thay đổi (nhỏ = nhạy hơn)
    min_ocr_score: float = 0.6       # bỏ các dòng OCR có độ tin cậy thấp
    upscale: float = 1.0             # tăng lên 1.5–2.0 nếu chữ trong game nhỏ
    similar_skip: float = 0.92       # chữ giống câu trước >= 92% thì coi như chưa đổi
    font_family: str = "Segoe UI"
    font_size: int = 14
    overlay_alpha: float = 0.9

    @classmethod
    def load(cls, path=None):
        cfg = cls()
        if not path:
            return cfg
        # utf-8-sig: đọc được cả file lưu từ Notepad có BOM
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        valid = {f.name for f in fields(cls)}
        for key, value in data.items():
            if key in valid:
                setattr(cfg, key, value)
            else:
                print(f"[config] Bỏ qua khoá không hợp lệ: {key}")
        # Mỗi profile có file bộ nhớ đệm riêng, VD: profiles/example.json -> cache/example.json
        if "cache_file" not in data:
            cfg.cache_file = f"cache/{Path(path).stem}.json"
        return cfg

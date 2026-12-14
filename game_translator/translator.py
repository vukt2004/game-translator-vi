"""Dịch bằng Gemini (streaming, có ngữ cảnh hội thoại) kèm bộ nhớ đệm."""
import json
import os
import re
import threading
import time
from pathlib import Path

from google import genai
from google.genai import errors, types


def normalize(text):
    """Chuẩn hoá chuỗi để làm khoá bộ nhớ đệm."""
    return re.sub(r"\s+", " ", text).strip().lower()


class Translator:
    def __init__(self, cfg, on_text, on_status):
        # on_text / on_status có thể bị gọi từ luồng phụ
        self.cfg = cfg
        self.on_text = on_text
        self.on_status = on_status
        # Đọc biến môi trường GEMINI_API_KEY (nếu có GOOGLE_API_KEY thì SDK ưu tiên key đó)
        # Mặc định SDK tự thử lại tới 5 lần (chờ tối đa 60 giây/lần) khi quá tải hoặc hết hạn mức,
        # khiến khung dịch đứng im rất lâu. Chỉ thử lại 1 lần, chờ ngắn, rồi báo lỗi để người dùng nhấn F9.
        self.client = genai.Client(http_options=types.HttpOptions(
            retry_options=types.HttpRetryOptions(attempts=2, initial_delay=0.5, max_delay=2.0)))
        self.lock = threading.Lock()
        self.job_id = 0
        self.history = []  # [(en, vi)]
        self.cache_path = Path(cfg.cache_file)
        self.cache = self._load_cache()

    def _load_cache(self):
        try:
            return json.loads(self.cache_path.read_text(encoding="utf-8-sig"))
        except Exception:
            return {}

    def _save_cache(self):
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.cache_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.cache, ensure_ascii=False, indent=0), encoding="utf-8")
        os.replace(tmp, self.cache_path)  # ghi nguyên tử

    def _system_prompt(self):
        gl = "\n".join(f"- {k} → {v}" for k, v in self.cfg.glossary.items()) or "(không có)"
        return (
            "Bạn là dịch giả game chuyên nghiệp, dịch tiếng Anh sang tiếng Việt.\n"
            f"Bối cảnh game: {self.cfg.game_context}\n"
            f"Thuật ngữ bắt buộc dùng đúng:\n{gl}\n"
            "Quy tắc:\n"
            "- Văn bản lấy từ OCR nên có thể sai chính tả hoặc bị ngắt dòng giữa câu: "
            "hãy hiểu đúng ý rồi dịch.\n"
            "- Dịch tự nhiên như lời thoại tiếng Việt, giữ giọng điệu, xưng hô nhất quán "
            "với các câu trước.\n"
            "- Giữ nguyên tên riêng, con số, ký hiệu phím (VD: [E], LB, RT).\n"
            "- Nếu có dòng tên nhân vật đứng trước lời thoại, giữ dạng 'Tên: lời thoại'.\n"
            "- CHỈ trả về bản dịch, không giải thích, không thêm ngoặc kép."
        )

    def _user_prompt(self, text):
        with self.lock:
            recent = list(self.history[-self.cfg.context_lines:])
        ctx = "\n".join(f"EN: {e}\nVI: {v}" for e, v in recent)
        head = f"Các câu trước (chỉ để tham khảo ngữ cảnh, KHÔNG dịch lại):\n{ctx}\n\n" if ctx else ""
        return f"{head}Dịch đoạn sau:\n{text}"

    def _remember(self, en, vi):
        with self.lock:
            self.history.append((en, vi))
            self.history = self.history[-self.cfg.context_lines:]

    def translate(self, text, ocr_ms, force=False):
        key = normalize(text)
        with self.lock:
            self.job_id += 1
            job = self.job_id
            cached = None if force else self.cache.get(key)
        if cached is not None:
            self._remember(text, cached)
            self.on_text(cached)
            self.on_status(f"OCR {ocr_ms:.0f} ms · lấy từ bộ nhớ đệm")
            return
        threading.Thread(target=self._run, args=(job, text, key, ocr_ms), daemon=True).start()

    def _run(self, job, text, key, ocr_ms):
        t0 = time.perf_counter()
        first_ms, out = None, ""
        try:
            stream = self.client.models.generate_content_stream(
                model=self.cfg.model,
                contents=self._user_prompt(text),
                config=types.GenerateContentConfig(
                    system_instruction=self._system_prompt(),
                    # Với Gemini, giới hạn này tính cả token "suy nghĩ" nên để rộng hơn 1024
                    max_output_tokens=2048,
                    thinking_config=types.ThinkingConfig(thinking_level=self.cfg.thinking_level),
                ),
            )
            for chunk in stream:
                if job != self.job_id:  # đã có câu mới -> bỏ câu này
                    return
                piece = chunk.text  # có thể là None (chunk không chứa chữ)
                if not piece:
                    continue
                if first_ms is None:
                    first_ms = (time.perf_counter() - t0) * 1000
                out += piece
                self.on_text(out)
        except errors.APIError as e:
            if job == self.job_id:
                if e.code == 429:
                    self.on_text("Lỗi dịch: đã hết hạn mức gọi API của Gemini (429). Đợi một lát rồi nhấn F9.")
                elif e.code in (500, 503, 504):
                    self.on_text(f"Lỗi dịch: máy chủ Gemini đang quá tải ({e.code}). Nhấn F9 để thử lại.")
                else:
                    self.on_text(f"Lỗi dịch: {e}")
            return
        except Exception as e:
            if job == self.job_id:
                self.on_text(f"Lỗi dịch: {e}")
            return

        out = out.strip()
        total_ms = (time.perf_counter() - t0) * 1000
        if not out:  # VD: bị bộ lọc an toàn chặn -> không lưu chuỗi rỗng vào bộ nhớ đệm
            if job == self.job_id:
                self.on_text("Lỗi dịch: Gemini không trả về bản dịch (nhấn F9 để thử lại)")
            return
        with self.lock:
            self.cache[key] = out
            try:
                self._save_cache()
            except Exception as e:
                print(f"[cache] Không lưu được: {e}")
        self._remember(text, out)
        if job == self.job_id:
            self.on_text(out)
            self.on_status(f"OCR {ocr_ms:.0f} ms · chữ đầu {first_ms or 0:.0f} ms · xong {total_ms:.0f} ms")

"""
Game Translator v2 - Dịch game tiếng Anh sang tiếng Việt
Luồng: Chụp màn hình -> phát hiện chữ mới & đứng yên -> OCR (RapidOCR)
       -> Claude Haiku (streaming, có ngữ cảnh) -> hiển thị
Phím tắt:
  F8  : chọn vùng hội thoại (kéo chuột, Esc huỷ)
  F9  : dịch lại ngay vùng hiện tại (bỏ qua bộ nhớ đệm)
  F10 : tạm dừng / tiếp tục tự động dịch
  Chuột phải vào khung dịch: thoát | Kéo chuột trái: di chuyển khung
"""
import os, re, json, time, queue, threading, difflib
import tkinter as tk

import numpy as np
import cv2
import mss
import keyboard
import anthropic
from rapidocr import RapidOCR

# ================== CẤU HÌNH ==================
GAME_CONTEXT = "Game nhập vai giả tưởng thời trung cổ. Lời thoại tự nhiên, đời thường."
GLOSSARY = {
    # "Từ tiếng Anh": "Cách dịch cố định",
    # "Mana": "Mana",
    # "The Order": "Hội Kỵ Sĩ",
}
MODEL = "claude-haiku-5-5"   # muốn dịch hay hơn (chậm hơn): "claude-sonnet-5-5"
POLL_MS = 100                # tần suất kiểm tra màn hình
STABLE_MS = 250              # chữ đứng yên bao lâu thì mới OCR (chống chữ chạy)
DIFF_THRESHOLD = 2.0         # độ nhạy phát hiện thay đổi (nhỏ = nhạy hơn)
MIN_OCR_SCORE = 0.6          # bỏ các dòng OCR có độ tin cậy thấp
UPSCALE = 1.0                # tăng lên 1.5–2.0 nếu chữ trong game nhỏ
SIMILAR_SKIP = 0.92          # chữ giống câu trước >= 92% thì coi như chưa đổi
CONTEXT_LINES = 4            # số câu trước gửi kèm để giữ mạch hội thoại
CACHE_FILE = "translation_cache.json"
FONT = ("Segoe UI", 14)
# ==============================================

try:  # sửa lệch toạ độ khi Windows bật scale 125%/150%
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass


def normalize(text):
    return re.sub(r"\s+", " ", text).strip().lower()


class Translator:
    def __init__(self, events):
        self.events = events
        self.client = anthropic.Anthropic()  # đọc biến môi trường ANTHROPIC_API_KEY
        self.lock = threading.Lock()
        self.job_id = 0
        self.history = []  # [(en, vi)]
        try:
            with open(CACHE_FILE, encoding="utf-8") as f:
                self.cache = json.load(f)
        except Exception:
            self.cache = {}

    def _system_prompt(self):
        gl = "\n".join(f"- {k} → {v}" for k, v in GLOSSARY.items()) or "(không có)"
        return (
            "Bạn là dịch giả game chuyên nghiệp, dịch tiếng Anh sang tiếng Việt.\n"
            f"Bối cảnh game: {GAME_CONTEXT}\n"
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
        ctx = "\n".join(f"EN: {e}\nVI: {v}" for e, v in self.history[-CONTEXT_LINES:])
        head = f"Các câu trước (chỉ để tham khảo ngữ cảnh, KHÔNG dịch lại):\n{ctx}\n\n" if ctx else ""
        return f"{head}Dịch đoạn sau:\n{text}"

    def _remember(self, en, vi):
        with self.lock:
            self.history.append((en, vi))
            self.history = self.history[-CONTEXT_LINES:]

    def _save_cache(self):
        tmp = CACHE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.cache, f, ensure_ascii=False, indent=0)
        os.replace(tmp, CACHE_FILE)

    def translate(self, text, ocr_ms, force=False):
        key = normalize(text)
        with self.lock:
            self.job_id += 1
            job = self.job_id
            cached = None if force else self.cache.get(key)
        if cached is not None:
            self._remember(text, cached)
            self.events.put(("text", cached))
            self.events.put(("status", f"OCR {ocr_ms:.0f} ms · lấy từ bộ nhớ đệm"))
            return
        threading.Thread(target=self._run, args=(job, text, key, ocr_ms), daemon=True).start()

    def _run(self, job, text, key, ocr_ms):
        t0 = time.perf_counter()
        first_ms, out = None, ""
        try:
            with self.client.messages.stream(
                model=MODEL,
                max_tokens=1024,
                system=self._system_prompt(),
                messages=[{"role": "user", "content": self._user_prompt(text)}],
            ) as stream:
                for chunk in stream.text_stream:
                    if job != self.job_id:      # đã có câu mới -> bỏ câu này
                        return
                    if first_ms is None:
                        first_ms = (time.perf_counter() - t0) * 1000
                    out += chunk
                    self.events.put(("text", out))
        except Exception as e:
            if job == self.job_id:
                self.events.put(("text", f"Lỗi dịch: {e}"))
            return

        out = out.strip()
        total_ms = (time.perf_counter() - t0) * 1000
        with self.lock:
            self.cache[key] = out
            try:
                self._save_cache()
            except Exception:
                pass
        self._remember(text, out)
        if job == self.job_id:
            self.events.put(("text", out))
            self.events.put(("status",
                f"OCR {ocr_ms:.0f} ms · chữ đầu {first_ms or 0:.0f} ms · xong {total_ms:.0f} ms"))


class ScreenWatcher(threading.Thread):
    """Theo dõi vùng chọn, chỉ OCR khi hình thay đổi rồi đứng yên."""
    def __init__(self, app):
        super().__init__(daemon=True)
        self.app = app

    def run(self):
        sct = mss.mss()  # mss phải được tạo trong chính luồng sử dụng nó
        prev, last_region = None, None
        dirty, last_change = False, 0.0
        while True:
            region = self.app.region
            if not self.app.auto or not region:
                time.sleep(0.1)
                continue
            if region != last_region:
                prev, last_region = None, dict(region)

            frame = np.asarray(sct.grab(region))                     # BGRA
            small = frame[::4, ::4, :3].mean(axis=2).astype(np.float32)
            diff = 999.0 if prev is None or prev.shape != small.shape else float(np.abs(small - prev).mean())
            prev = small
            now = time.monotonic()

            if diff > DIFF_THRESHOLD:
                dirty, last_change = True, now
            elif dirty and (now - last_change) * 1000 >= STABLE_MS:
                dirty = False
                self.app.process_frame(frame)
            time.sleep(POLL_MS / 1000)


class App:
    def __init__(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.events = queue.Queue()
        self.region = None
        self.auto = True
        self.last_text = ""
        self.ocr_lock = threading.Lock()

        if not os.environ.get("ANTHROPIC_API_KEY"):
            print("CHƯA ĐẶT ANTHROPIC_API_KEY! Xem hướng dẫn cài đặt.")
        print("Đang khởi tạo OCR...")
        self.ocr_engine = RapidOCR()
        self.translator = Translator(self.events)
        self._build_overlay()

        keyboard.add_hotkey("f8", lambda: self.events.put(("cmd", "select")))
        keyboard.add_hotkey("f9", lambda: self.events.put(("cmd", "manual")))
        keyboard.add_hotkey("f10", lambda: self.events.put(("cmd", "toggle")))

        ScreenWatcher(self).start()
        self.root.after(30, self._poll)
        print("Sẵn sàng! F8 chọn vùng hội thoại.")

    # ---------- Khung hiển thị ----------
    def _build_overlay(self):
        ov = tk.Toplevel(self.root)
        ov.overrideredirect(True)
        ov.attributes("-topmost", True)
        ov.attributes("-alpha", 0.9)
        ov.configure(bg="#111111")
        self.label = tk.Label(ov, text="F8: chọn vùng hội thoại", fg="white", bg="#111111",
                              font=FONT, wraplength=600, justify="left", padx=12, pady=6)
        self.label.pack(anchor="w")
        self.status = tk.Label(ov, text="", fg="#888888", bg="#111111",
                               font=("Segoe UI", 9), padx=12)
        self.status.pack(anchor="w")
        for w in (self.label, self.status, ov):
            w.bind("<ButtonPress-1>", self._start_drag)
            w.bind("<B1-Motion>", self._drag)
            w.bind("<Button-3>", lambda e: self.quit())
        ov.geometry("+50+50")
        self.overlay = ov

    def _start_drag(self, e):
        self._dx = e.x_root - self.overlay.winfo_x()
        self._dy = e.y_root - self.overlay.winfo_y()

    def _drag(self, e):
        self.overlay.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    # ---------- Chọn vùng ----------
    def select_region(self):
        sel = tk.Toplevel(self.root)
        sel.attributes("-fullscreen", True)
        sel.attributes("-alpha", 0.3)
        sel.attributes("-topmost", True)
        cv = tk.Canvas(sel, cursor="cross", bg="black", highlightthickness=0)
        cv.pack(fill="both", expand=True)
        st = {}

        def down(e):
            st.update(x=e.x_root, y=e.y_root, cx=e.x, cy=e.y)
            st["rect"] = cv.create_rectangle(e.x, e.y, e.x, e.y, outline="red", width=3)

        def move(e):
            if "rect" in st:
                cv.coords(st["rect"], st["cx"], st["cy"], e.x, e.y)

        def up(e):
            if "x" not in st:
                return
            x1, x2 = sorted((st["x"], e.x_root))
            y1, y2 = sorted((st["y"], e.y_root))
            sel.destroy()
            if x2 - x1 > 10 and y2 - y1 > 10:
                self.last_text = ""
                self.region = {"left": x1, "top": y1, "width": x2 - x1, "height": y2 - y1}
                self.label.config(wraplength=max(300, x2 - x1))
                # Khung dịch đặt NGOÀI vùng chọn để OCR không đọc nhầm bản dịch
                self.overlay.geometry(f"+{x1}+{y2 + 8}")
                self.label.config(text="Đã chọn vùng. Đang theo dõi...")

        cv.bind("<ButtonPress-1>", down)
        cv.bind("<B1-Motion>", move)
        cv.bind("<ButtonRelease-1>", up)
        sel.bind("<Escape>", lambda e: sel.destroy())
        sel.focus_force()

    # ---------- OCR ----------
    def ocr(self, frame):
        img = np.ascontiguousarray(frame[:, :, :3])  # BGR
        if UPSCALE != 1.0:
            img = cv2.resize(img, None, fx=UPSCALE, fy=UPSCALE, interpolation=cv2.INTER_CUBIC)
        with self.ocr_lock:
            res = self.ocr_engine(img)
        txts = getattr(res, "txts", None) or ()
        scores = getattr(res, "scores", None) or ()
        lines = [t for t, s in zip(txts, scores) if s >= MIN_OCR_SCORE]
        return "\n".join(lines).strip()

    def process_frame(self, frame, force=False):
        t0 = time.perf_counter()
        text = self.ocr(frame)
        ocr_ms = (time.perf_counter() - t0) * 1000
        if not text:
            self.last_text = ""
            if force:
                self.events.put(("text", "(Không tìm thấy chữ)"))
            return
        if not force and difflib.SequenceMatcher(None, text, self.last_text).ratio() >= SIMILAR_SKIP:
            return  # chữ gần như không đổi (OCR rung nhẹ) -> bỏ qua
        self.last_text = text
        self.translator.translate(text, ocr_ms, force)

    def manual_translate(self):
        if not self.region:
            self.label.config(text="Chưa chọn vùng! Nhấn F8 trước.")
            return
        region = dict(self.region)

        def job():
            with mss.mss() as sct:
                frame = np.asarray(sct.grab(region))
            self.process_frame(frame, force=True)
        threading.Thread(target=job, daemon=True).start()

    # ---------- Vòng lặp sự kiện ----------
    def _poll(self):
        try:
            while True:
                kind, val = self.events.get_nowait()
                if kind == "cmd":
                    if val == "select":
                        self.select_region()
                    elif val == "manual":
                        self.manual_translate()
                    elif val == "toggle":
                        self.auto = not self.auto
                        self.status.config(text=f"Tự động dịch: {'BẬT' if self.auto else 'TẠM DỪNG'}")
                elif kind == "text":
                    self.label.config(text=val)
                elif kind == "status":
                    self.status.config(text=val)
        except queue.Empty:
            pass
        self.root.after(30, self._poll)

    def quit(self):
        keyboard.unhook_all()
        self.root.destroy()
        os._exit(0)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    App().run()
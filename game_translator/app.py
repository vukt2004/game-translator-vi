"""Điều phối: phím tắt, luồng theo dõi màn hình, OCR, dịch và giao diện.
tkinter CHỈ được gọi từ luồng chính: luồng phụ đẩy sự kiện vào self.events,
_poll (chạy ở luồng chính) lấy ra và cập nhật giao diện."""
import difflib
import os
import queue
import threading
import time
import tkinter as tk

import keyboard

from .capture import ScreenWatcher, grab
from .ocr import OcrEngine
from .overlay import Overlay, select_region
from .translator import Translator


class App:
    def __init__(self, cfg):
        self.cfg = cfg
        self.root = tk.Tk()
        self.root.withdraw()
        self.events = queue.Queue()
        self.region = None
        self.auto = True
        self.last_text = ""

        print("Đang khởi tạo OCR...")
        self.ocr = OcrEngine(cfg)
        self.translator = Translator(
            cfg,
            on_text=lambda t: self.events.put(("text", t)),
            on_status=lambda s: self.events.put(("status", s)),
        )
        self.overlay = Overlay(self.root, cfg, on_quit=self.quit)

        # Callback phím tắt chạy ở luồng của keyboard: chỉ đẩy lệnh vào queue
        keyboard.add_hotkey("f8", lambda: self.events.put(("cmd", "select")))
        keyboard.add_hotkey("f9", lambda: self.events.put(("cmd", "manual")))
        keyboard.add_hotkey("f10", lambda: self.events.put(("cmd", "toggle")))

        ScreenWatcher(
            cfg,
            get_region=lambda: self.region,
            is_enabled=lambda: self.auto,
            on_stable_frame=self.process_frame,
        ).start()
        self.root.after(30, self._poll)
        print("Sẵn sàng! F8 chọn vùng hội thoại.")

    # ---------- Xử lý ảnh (luồng phụ) ----------
    def process_frame(self, frame, force=False):
        t0 = time.perf_counter()
        text = self.ocr.read(frame)
        ocr_ms = (time.perf_counter() - t0) * 1000
        if not text:
            self.last_text = ""
            if force:
                self.events.put(("text", "(Không tìm thấy chữ)"))
            return
        if not force and difflib.SequenceMatcher(None, text, self.last_text).ratio() >= self.cfg.similar_skip:
            return  # chữ gần như không đổi (OCR rung nhẹ) -> bỏ qua
        self.last_text = text
        self.translator.translate(text, ocr_ms, force)

    def manual_translate(self):
        if not self.region:
            self.overlay.set_text("Chưa chọn vùng! Nhấn F8 trước.")
            return
        region = dict(self.region)
        # force=True: bỏ qua kiểm tra giống câu trước và bỏ qua bộ nhớ đệm
        threading.Thread(target=lambda: self.process_frame(grab(region), force=True),
                         daemon=True).start()

    def _on_region_selected(self, region):
        self.last_text = ""
        self.region = region
        self.overlay.place_below(region)
        self.overlay.set_text("Đã chọn vùng. Đang theo dõi...")

    # ---------- Vòng lặp sự kiện (luồng chính) ----------
    def _poll(self):
        try:
            while True:
                kind, val = self.events.get_nowait()
                if kind == "cmd":
                    if val == "select":
                        select_region(self.root, self._on_region_selected)
                    elif val == "manual":
                        self.manual_translate()
                    elif val == "toggle":
                        self.auto = not self.auto
                        self.overlay.set_status("Tự động dịch: BẬT" if self.auto else "Tự động dịch: TẠM DỪNG")
                elif kind == "text":
                    self.overlay.set_text(val)
                elif kind == "status":
                    self.overlay.set_status(val)
        except queue.Empty:
            pass
        self.root.after(30, self._poll)

    def quit(self):
        keyboard.unhook_all()
        self.root.destroy()
        os._exit(0)

    def run(self):
        self.root.mainloop()

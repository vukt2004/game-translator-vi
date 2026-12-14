"""Điều phối: phím tắt, luồng theo dõi màn hình, OCR, dịch và giao diện.
tkinter CHỈ được gọi từ luồng chính: luồng phụ đẩy sự kiện vào self.events,
_poll (chạy ở luồng chính) lấy ra và cập nhật giao diện."""
import difflib
import os
import queue
import threading
import time
import tkinter as tk
from dataclasses import fields

import keyboard

from .capture import ScreenWatcher, grab
from .config import Config
from .ocr import OcrEngine
from .overlay import Overlay, select_region
from .settings import SettingsWindow
from .translator import Translator


class App:
    def __init__(self, cfg, profile=None):
        self.cfg = cfg
        self.profile = profile  # đường dẫn file profile đang dùng (None = cấu hình mặc định)
        self.root = tk.Tk()
        self.root.withdraw()
        self.events = queue.Queue()
        self.region = None
        self.auto = True
        self.last_text = ""
        self.settings = None

        self.overlay = Overlay(self.root, cfg, menu_items=[
            ("Cài đặt...  (F7)", self.open_settings),
            ("Chọn vùng hội thoại  (F8)", lambda: self.events.put(("cmd", "select"))),
            ("Dịch lại  (F9)", self.manual_translate),
            ("Tạm dừng / tiếp tục  (F10)", self.toggle_auto),
            None,
            ("Thoát  (Ctrl+F10)", self.quit),
        ])
        self.overlay.set_text("Đang khởi tạo OCR...")
        self.root.update()  # hiện khung dịch ngay, khởi tạo OCR mất vài giây

        print("Đang khởi tạo OCR...")
        self.ocr = OcrEngine(cfg)
        self.translator = Translator(
            cfg,
            on_text=lambda t: self.events.put(("text", t)),
            on_status=lambda s: self.events.put(("status", s)),
        )
        self.overlay.set_text("F8: chọn vùng hội thoại")

        # Callback phím tắt chạy ở luồng của keyboard: chỉ đẩy lệnh vào queue
        keyboard.add_hotkey("f7", lambda: self.events.put(("cmd", "settings")))
        keyboard.add_hotkey("f8", lambda: self.events.put(("cmd", "select")))
        keyboard.add_hotkey("f9", lambda: self.events.put(("cmd", "manual")))
        keyboard.add_hotkey("f10", lambda: self.events.put(("cmd", "toggle")))
        # Thư viện keyboard so khớp đúng cả tổ hợp phím đang nhấn: Ctrl+F10 không kích hoạt F10
        keyboard.add_hotkey("ctrl+f10", lambda: self.events.put(("cmd", "quit")))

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
        if self.overlay.place_near(region):
            self.overlay.set_text("Đã chọn vùng. Đang theo dõi...")
        else:
            self.overlay.set_text("Vùng chọn gần kín màn hình nên khung dịch phải đè lên nó: OCR có thể "
                                  "đọc nhầm cả bản dịch. Nhấn F8 chọn vùng nhỏ hơn, chỉ quanh khung thoại.")

    def toggle_auto(self):
        self.auto = not self.auto
        self.overlay.set_status("Tự động dịch: BẬT" if self.auto else "Tự động dịch: TẠM DỪNG")

    # ---------- Cài đặt (luồng chính) ----------
    def _settings_open(self):
        return self.settings is not None and self.settings.win.winfo_exists()

    def open_settings(self):
        if self._settings_open():
            self.settings.win.lift()
            self.settings.win.focus_force()
            return
        self.settings = SettingsWindow(self.root, cfg=self.cfg, profile=self.profile, mode="live",
                                       on_apply=self.apply_config, on_close=self._settings_closed)

    def toggle_settings(self):
        """F7: mở bảng cài đặt, hoặc đóng nếu đang mở (còn thay đổi chưa lưu thì bảng hỏi trước)."""
        if self._settings_open():
            self.settings.close()
        else:
            self.open_settings()

    def _settings_closed(self):
        # Có thể vừa "lưu thành profile mới" khi đang chạy cấu hình mặc định
        self.profile = self.settings.profile
        self.settings = None

    def apply_config(self, new_cfg):
        """Chép cấu hình mới vào self.cfg (đối tượng dùng chung với mọi module) để áp dụng ngay.
        Giữ nguyên cache_file: bộ nhớ đệm của profile đang chạy không đổi."""
        for f in fields(Config):
            if f.name != "cache_file":
                setattr(self.cfg, f.name, getattr(new_cfg, f.name))
        self.translator.reconfigure()
        self.overlay.apply_style()
        self.overlay.set_status("Đã áp dụng cài đặt mới")

    # ---------- Vòng lặp sự kiện (luồng chính) ----------
    def _poll(self):
        try:
            while True:
                kind, val = self.events.get_nowait()
                if kind == "cmd":
                    if val == "settings":
                        self.toggle_settings()
                    elif val == "select":
                        select_region(self.root, self._on_region_selected)
                    elif val == "manual":
                        self.manual_translate()
                    elif val == "toggle":
                        self.toggle_auto()
                    elif val == "quit":
                        self.quit()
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

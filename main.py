"""Game Translator VI - Dịch màn hình game tiếng Anh sang tiếng Việt.
Chạy không kèm --profile (hoặc chưa có API key): mở cửa sổ cài đặt trước.
Phím tắt:
  F7  : mở / đóng bảng cài đặt overlay
  F8  : chọn vùng hội thoại (kéo chuột, Esc huỷ)
  F9  : dịch lại ngay vùng hiện tại (bỏ qua bộ nhớ đệm)
  F10 : tạm dừng / tiếp tục tự động dịch
  Ctrl+F10 : thoát chương trình
  Chuột phải vào khung dịch: menu (cài đặt, thoát...) | Kéo chuột trái: di chuyển khung
"""
import argparse
import os
import sys
import traceback
from pathlib import Path

from game_translator.paths import APP_DIR

LOG_FILE = APP_DIR / "game_translator.log"


def setup_log():
    """Bản .exe không có cửa sổ console (sys.stdout là None): ghi mọi thông báo và lỗi vào file log."""
    if sys.stdout is None or sys.stderr is None:
        log = open(LOG_FILE, "w", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log


def show_fatal_error(exc):
    traceback.print_exception(exc)
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Game Translator VI - Lỗi",
                             f"Chương trình gặp lỗi và phải dừng:\n\n{exc}\n\nChi tiết trong file:\n{LOG_FILE}")
        root.destroy()
    except Exception:
        traceback.print_exc()


def main():
    parser = argparse.ArgumentParser(description="Dịch màn hình game tiếng Anh sang tiếng Việt")
    parser.add_argument("--profile", help="đường dẫn file profile JSON, VD: profiles/example.json "
                                          "(bỏ trống để chọn trong cửa sổ cài đặt)")
    args = parser.parse_args()
    profile = None
    if args.profile:
        # Đường dẫn tương đối: tìm theo thư mục hiện tại trước, không thấy thì tìm trong thư mục
        # chương trình (VD: mở .exe bằng shortcut, thư mục hiện tại là nơi khác)
        profile = Path(args.profile)
        if not profile.is_absolute() and not profile.exists() and (APP_DIR / profile).exists():
            profile = APP_DIR / profile
        profile = profile.resolve()

    # .env, profiles/ và cache/ luôn nằm trong thư mục chương trình, dù mở từ đâu (VD: từ shortcut)
    os.chdir(APP_DIR)
    from dotenv import load_dotenv
    load_dotenv(APP_DIR / ".env")

    # Sửa lệch toạ độ khi Windows bật scale 125%/150%. PHẢI chạy trước khi tạo cửa sổ tkinter.
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass

    from game_translator.app import App
    from game_translator.config import Config
    from game_translator.settings import run_launcher

    has_key = bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))
    if profile and has_key:
        cfg = Config.load(profile)
    else:
        # Thiếu key thì phải mở cửa sổ cài đặt: SDK Gemini báo lỗi ngay khi tạo client nếu không có key
        result = run_launcher(profile)
        if result is None:
            return  # người dùng đóng cửa sổ cài đặt
        cfg, profile = result

    App(cfg, profile).run()


if __name__ == "__main__":
    setup_log()
    try:
        main()
    except Exception as e:
        show_fatal_error(e)
        sys.exit(1)

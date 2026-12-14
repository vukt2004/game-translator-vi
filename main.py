"""Game Translator VI - Dịch màn hình game tiếng Anh sang tiếng Việt.
Chạy không kèm --profile (hoặc chưa có API key): mở cửa sổ cài đặt trước.
Phím tắt:
  F7  : mở / đóng bảng cài đặt overlay
  F8  : chọn vùng hội thoại (kéo chuột, Esc huỷ)
  F9  : dịch lại ngay vùng hiện tại (bỏ qua bộ nhớ đệm)
  F10 : tạm dừng / tiếp tục tự động dịch
  Chuột phải vào khung dịch: menu (cài đặt, thoát...) | Kéo chuột trái: di chuyển khung
"""
import argparse
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent


def main():
    load_dotenv(ROOT / ".env")

    parser = argparse.ArgumentParser(description="Dịch màn hình game tiếng Anh sang tiếng Việt")
    parser.add_argument("--profile", help="đường dẫn file profile JSON, VD: profiles/example.json "
                                          "(bỏ trống để chọn trong cửa sổ cài đặt)")
    args = parser.parse_args()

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
    if args.profile and has_key:
        cfg, profile = Config.load(args.profile), Path(args.profile)
    else:
        # Thiếu key thì phải mở cửa sổ cài đặt: SDK Gemini báo lỗi ngay khi tạo client nếu không có key
        result = run_launcher(Path(args.profile) if args.profile else None)
        if result is None:
            return  # người dùng đóng cửa sổ cài đặt
        cfg, profile = result

    App(cfg, profile).run()


if __name__ == "__main__":
    main()

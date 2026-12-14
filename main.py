"""Game Translator VI - Dịch màn hình game tiếng Anh sang tiếng Việt.
Phím tắt:
  F8  : chọn vùng hội thoại (kéo chuột, Esc huỷ)
  F9  : dịch lại ngay vùng hiện tại (bỏ qua bộ nhớ đệm)
  F10 : tạm dừng / tiếp tục tự động dịch
  Chuột phải vào khung dịch: thoát | Kéo chuột trái: di chuyển khung
"""
import argparse
import os
import sys

from dotenv import load_dotenv


def main():
    load_dotenv()

    parser = argparse.ArgumentParser(description="Dịch màn hình game tiếng Anh sang tiếng Việt")
    parser.add_argument("--profile", help="đường dẫn file profile JSON, VD: profiles/example.json")
    args = parser.parse_args()

    # Kiểm tra key TRƯỚC khi tạo client Gemini (SDK báo lỗi ngay khi khởi tạo nếu thiếu key)
    if not (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")):
        print("Chưa có GEMINI_API_KEY. Tạo file .env theo mẫu .env.example rồi chạy lại.")
        sys.exit(1)

    # Sửa lệch toạ độ khi Windows bật scale 125%/150%. PHẢI chạy trước khi tạo cửa sổ tkinter.
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass

    from game_translator.app import App
    from game_translator.config import Config

    App(Config.load(args.profile)).run()


if __name__ == "__main__":
    main()

"""Thư mục gốc của chương trình: nơi đặt .env, profiles/, cache/ và file log.
- Chạy từ mã nguồn: thư mục dự án (chứa main.py).
- Chạy từ bản đóng gói (.exe của PyInstaller): thư mục chứa file .exe, KHÔNG phải thư mục
  _internal/ nơi PyInstaller giải nén thư viện."""
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
APP_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent.parent

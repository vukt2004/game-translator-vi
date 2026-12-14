"""Đóng gói chương trình thành thư mục chạy được trên Windows (không cần cài Python).
Cách dùng:  python build.py
Kết quả:
  dist/GameTranslatorVI/          thư mục chương trình (chạy GameTranslatorVI.exe)
  dist/GameTranslatorVI-<phiên bản>.zip   bản nén để chia sẻ
Bản đóng gói KHÔNG chứa .env (API key) và cache/ của máy này."""
import shutil
import subprocess
import sys
from pathlib import Path

from game_translator import __version__

ROOT = Path(__file__).resolve().parent
NAME = "GameTranslatorVI"
DIST = ROOT / "dist"
APP = DIST / NAME

# Thư viện có trên máy nhưng chương trình không dùng. RapidOCR có mã tuỳ chọn chạy bằng PyTorch,
# Paddle, OpenVINO...: nếu không loại ra, PyInstaller sẽ gói cả PyTorch (vài GB) vào.
EXCLUDES = [
    "torch", "torchvision", "torchaudio", "paddle", "openvino", "tensorrt", "MNN", "tensorflow",
    "matplotlib", "pandas", "scipy", "IPython", "jupyter", "notebook",
    "PyQt5", "PyQt6", "PySide2", "PySide6",
]


def main():
    cmd = [
        sys.executable, "-m", "PyInstaller", "main.py",
        "--name", NAME,
        "--onedir",        # thư mục: khởi động nhanh hơn --onefile (không phải giải nén ~200 MB mỗi lần chạy)
        "--windowed",      # không hiện cửa sổ console; thông báo ghi vào game_translator.log
        "--noconfirm", "--clean",
        # Mô hình OCR (.onnx) và file cấu hình .yaml của RapidOCR; các module nạp động bên trong
        "--collect-data", "rapidocr",
        "--collect-submodules", "rapidocr",
        "--distpath", str(DIST), "--workpath", str(ROOT / "build"),
    ]
    for mod in EXCLUDES:
        cmd += ["--exclude-module", mod]
    print(">", " ".join(cmd))
    subprocess.run(cmd, cwd=ROOT, check=True)

    # DLL đọc/ghi video của OpenCV (~70 MB): chương trình chỉ dùng cv2.resize, OpenCV chỉ nạp
    # các DLL này khi mở video nên bỏ đi an toàn
    for dll in (APP / "_internal" / "cv2").glob("opencv_videoio_ffmpeg*.dll"):
        print(f"Bỏ {dll.name} ({dll.stat().st_size / 1e6:.0f} MB)")
        dll.unlink()

    # File người dùng cần thấy và sửa được: đặt cạnh file .exe
    shutil.copytree(ROOT / "profiles", APP / "profiles", dirs_exist_ok=True)
    shutil.copy2(ROOT / "README.md", APP / "README.md")
    shutil.copy2(ROOT / ".env.example", APP / ".env.example")
    for secret in (APP / ".env", APP / "cache"):
        if secret.exists():
            raise SystemExit(f"LỖI: bản đóng gói chứa {secret.name}, không được chia sẻ!")

    archive = shutil.make_archive(str(DIST / f"{NAME}-{__version__}"), "zip", DIST, NAME)
    size = sum(f.stat().st_size for f in APP.rglob("*") if f.is_file()) / 1e6
    print(f"\nXong: {APP} ({size:.0f} MB)\nBản nén: {archive} ({Path(archive).stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()

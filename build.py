"""Đóng gói chương trình thành thư mục chạy được trên Windows (không cần cài Python).
Cách dùng:  python build.py
Kết quả:
  dist/GameTranslatorVI/          thư mục chương trình (chạy GameTranslatorVI.exe)
  dist/GameTranslatorVI-<phiên bản>.zip   bản nén để chia sẻ
Bản đóng gói KHÔNG chứa .env (API key) và cache/ của máy này.
Nếu đang dùng chương trình thẳng từ dist/GameTranslatorVI/, dữ liệu của bạn trong đó (.env, cache/,
profile đã sửa) được cất sang chỗ khác trong lúc đóng gói rồi trả lại, không bị mất."""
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

# Dữ liệu người dùng sinh ra khi chạy thẳng từ dist/GameTranslatorVI/: PyInstaller xoá cả thư mục
# trước khi đóng gói, nên phải cất đi rồi trả lại (sau khi đã nén xong bản sạch để chia sẻ)
USER_DATA = [".env", "cache", "profiles", "game_translator.log"]
BACKUP = DIST / "_du_lieu_tam"


def app_running():
    exe = APP / f"{NAME}.exe"
    if not exe.exists():
        return False
    try:
        with open(exe, "r+b"):  # Windows không cho mở ghi file .exe đang chạy
            return False
    except PermissionError:
        return True


def backup_user_data():
    if BACKUP.exists():
        raise SystemExit(f"Thư mục {BACKUP} còn sót từ lần đóng gói trước bị lỗi. Chép dữ liệu trong đó "
                         f"(.env, cache, profiles) về {APP} nếu cần, xoá thư mục đó rồi chạy lại.")
    moved = []
    for name in USER_DATA:
        if (APP / name).exists():
            BACKUP.mkdir(parents=True, exist_ok=True)
            shutil.move(APP / name, BACKUP / name)
            moved.append(name)
    if moved:
        print(f"Đã cất tạm dữ liệu người dùng: {', '.join(moved)}")
    return moved


def restore_user_data(moved):
    APP.mkdir(parents=True, exist_ok=True)
    for name in moved:
        src, dst = BACKUP / name, APP / name
        if name == "profiles":
            # Profile bạn đã sửa hoặc tạo thêm được giữ, kể cả khi mã nguồn có bản khác
            dst.mkdir(exist_ok=True)
            for f in src.iterdir():
                if (dst / f.name).exists() and (dst / f.name).read_bytes() != f.read_bytes():
                    print(f"  Giữ bản profiles/{f.name} của bạn (bản trong mã nguồn khác, xem thư mục profiles/ của dự án)")
                shutil.copy2(f, dst / f.name)
            shutil.rmtree(src)
        else:
            if dst.is_dir():
                shutil.rmtree(dst)
            elif dst.exists():
                dst.unlink()
            shutil.move(src, dst)
    if BACKUP.exists() and not any(BACKUP.iterdir()):
        BACKUP.rmdir()
    if moved:
        print(f"Đã trả lại dữ liệu người dùng vào {APP}")


def main():
    if app_running():
        raise SystemExit(f"{NAME}.exe trong {APP} đang chạy: hãy thoát chương trình rồi chạy lại build.py.")
    moved = backup_user_data()
    try:
        build()
    finally:
        restore_user_data(moved)


def build():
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

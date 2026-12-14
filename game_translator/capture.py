"""Chụp màn hình và theo dõi thay đổi trong vùng chọn."""
import threading
import time

import mss
import numpy as np


def grab(region):
    """Chụp một lần (dùng cho dịch thủ công ở luồng phụ). Trả về mảng BGRA."""
    with mss.mss() as sct:
        return np.asarray(sct.grab(region))


class ScreenWatcher(threading.Thread):
    """Theo dõi vùng chọn, chỉ OCR khi hình thay đổi rồi đứng yên."""

    def __init__(self, cfg, get_region, is_enabled, on_stable_frame):
        super().__init__(daemon=True)
        self.cfg = cfg
        self.get_region = get_region
        self.is_enabled = is_enabled
        self.on_stable_frame = on_stable_frame

    def run(self):
        sct = mss.mss()  # mss phải được tạo trong chính luồng sử dụng nó
        prev, last_region = None, None
        dirty, last_change = False, 0.0
        while True:
            region = self.get_region()
            if not self.is_enabled() or not region:
                time.sleep(0.1)
                continue
            if region != last_region:
                prev, last_region = None, dict(region)

            frame = np.asarray(sct.grab(region))  # BGRA
            small = frame[::4, ::4, :3].mean(axis=2).astype(np.float32)
            if prev is None or prev.shape != small.shape:
                diff = float("inf")
            else:
                diff = float(np.abs(small - prev).mean())
            prev = small
            now = time.monotonic()

            if diff > self.cfg.diff_threshold:
                dirty, last_change = True, now
            elif dirty and (now - last_change) * 1000 >= self.cfg.stable_ms:
                dirty = False
                self.on_stable_frame(frame)
            time.sleep(self.cfg.poll_ms / 1000)

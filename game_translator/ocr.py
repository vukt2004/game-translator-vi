"""Nhận dạng chữ bằng RapidOCR."""
import threading

import cv2
import numpy as np
from rapidocr import RapidOCR


class OcrEngine:
    def __init__(self, cfg):
        self.cfg = cfg
        self.engine = RapidOCR()
        # Luồng watcher và luồng F9 có thể gọi OCR cùng lúc
        self.lock = threading.Lock()

    def read(self, frame_bgra):
        img = np.ascontiguousarray(frame_bgra[:, :, :3])  # BGR
        if self.cfg.upscale != 1.0:
            img = cv2.resize(img, None, fx=self.cfg.upscale, fy=self.cfg.upscale,
                             interpolation=cv2.INTER_CUBIC)
        with self.lock:
            res = self.engine(img)
        txts = getattr(res, "txts", None) or ()
        scores = getattr(res, "scores", None) or ()
        lines = [t for t, s in zip(txts, scores) if s >= self.cfg.min_ocr_score]
        return "\n".join(lines).strip()

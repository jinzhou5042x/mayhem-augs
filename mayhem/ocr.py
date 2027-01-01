"""Card titles via the OCR engine built into Windows. Fully offline."""
from __future__ import annotations

import cv2
import numpy as np


def create_reader():
    """Return callable(gray) -> str, or None when Windows has no English OCR language."""
    try:
        from winrt.windows.globalization import Language
        from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
        from winrt.windows.media.ocr import OcrEngine
        from winrt.windows.storage.streams import DataWriter
        engine = (OcrEngine.try_create_from_language(Language("en-US"))
                  or OcrEngine.try_create_from_user_profile_languages())
    except (ImportError, OSError):
        return None
    if engine is None:
        return None

    def read(gray: np.ndarray) -> str:
        scale = 130 / gray.shape[0]
        img = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        img = cv2.copyMakeBorder(255 - img, 20, 20, 20, 20, cv2.BORDER_REPLICATE)
        writer = DataWriter()
        writer.write_bytes(img.tobytes())
        bitmap = SoftwareBitmap.create_copy_from_buffer(
            writer.detach_buffer(), BitmapPixelFormat.GRAY8, img.shape[1], img.shape[0])
        return engine.recognize_async(bitmap).get().text

    return read

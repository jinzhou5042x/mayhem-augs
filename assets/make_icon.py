"""Draws assets/icon.ico and logo.png: three tier-coloured chevrons rising inside a gold hexagon."""
import struct
from pathlib import Path

import cv2
import numpy as np

SIZES = (16, 24, 32, 48, 64, 128, 256)
N = 1024                                        # drawn large, then shrunk for smooth edges


def bgra(rgb: str):
    return (int(rgb[4:6], 16), int(rgb[2:4], 16), int(rgb[0:2], 16), 255)


def hexagon(radius: float):
    angles = np.radians(np.arange(6) * 60 - 90)
    return np.int32(np.stack([N / 2 + radius * np.cos(angles), N / 2 + radius * np.sin(angles)], 1).round())


def draw(size: int) -> np.ndarray:
    small = size <= 24                          # fewer, thicker shapes stay readable
    img = np.zeros((N, N, 4), np.uint8)
    cv2.fillPoly(img, [hexagon(506)], bgra("e3b55b"))
    cv2.fillPoly(img, [hexagon(430 if small else 456)], bgra("10181d"))
    chevrons = (("ff5a5f", 240), ("ffd93d", 480)) if small else \
               (("ff5a5f", 200), ("ff9f43", 365), ("ffd93d", 530))
    half, rise, thick = (220, 130, 160) if small else (215, 150, 108)
    for color, top in chevrons:
        mid = N // 2
        cv2.fillPoly(img, [np.int32([(mid, top), (mid + half, top + rise), (mid + half, top + rise + thick),
                                     (mid, top + thick), (mid - half, top + rise + thick),
                                     (mid - half, top + rise)])], bgra(color))
    alpha = img[..., 3:] / 255.0                # premultiply so edges do not darken
    out = cv2.resize(np.dstack([img[..., :3] * alpha, alpha * 255]), (size, size), interpolation=cv2.INTER_AREA)
    a = out[..., 3:]
    out[..., :3] = np.divide(out[..., :3] * 255, a, out=np.zeros_like(out[..., :3]), where=a > 0)
    return out.round().clip(0, 255).astype(np.uint8)


def main():
    images = [cv2.imencode(".png", draw(s))[1].tobytes() for s in SIZES]
    offset = 6 + 16 * len(images)
    head = struct.pack("<HHH", 0, 1, len(images))
    for size, png in zip(SIZES, images):
        head += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(png), offset)
        offset += len(png)
    Path(__file__).with_name("icon.ico").write_bytes(head + b"".join(images))
    Path(__file__).with_name("logo.png").write_bytes(images[-1])


if __name__ == "__main__":
    main()

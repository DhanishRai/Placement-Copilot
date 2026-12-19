"""Export the right-hand take on one shared canvas (Pillow, NumPy, OpenCV)."""
from pathlib import Path
import re

import cv2
import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[1] / "public/assets/mascots"
TAKE = "Animate_mascot_running_loop_8f6669f4_frames"
SOURCE = ROOT / "references" / TAKE / TAKE
DEST = ROOT / "running"
WINDOW = (640, 40, 1280, 680)


def key_magenta(image):
    rgb = np.asarray(image, dtype=np.float32)
    red, green, blue = rgb.transpose(2, 0, 1)
    spill = np.maximum(0, np.minimum(red, blue) - green)
    # Estimate the local backing colour from strongly magenta pixels. The
    # backing varies across the shot, so an exact hex match leaves a halo.
    backing = (spill > 100).astype(np.float32)
    weight = cv2.GaussianBlur(backing, (0, 0), 4)
    key = cv2.GaussianBlur(backing * spill, (0, 0), 4) / np.maximum(weight, .001)
    coverage = 1 - spill / np.maximum(key, 110)
    alpha = np.clip((coverage - .10) / .86, 0, 1)
    distance = cv2.distanceTransform((spill > 25).astype(np.uint8), cv2.DIST_L2, 3)
    alpha[distance > 2.8] = 0
    # Only neutralise contamination where both red and blue exceed green.
    # This retains the yellow/lime lettering, faces, and black keylines.
    contaminated = spill > 3
    cleaned = rgb.copy()
    for channel in (0, 2):
        cleaned[:, :, channel] = np.where(contaminated, green, rgb[:, :, channel])
    return Image.fromarray(np.dstack((cleaned, 255 * alpha)).round().astype(np.uint8))


def main():
    frames = sorted(SOURCE.glob("frame_*.jpg"), key=lambda p: int(re.fullmatch(r"frame_(\d+)", p.stem)[1]))
    if [p.name for p in frames] != [f"frame_{i:03}.jpg" for i in range(1, 65)]:
        raise ValueError("Expected consecutive source frames 001 through 064")
    DEST.mkdir(exist_ok=True)
    for frame in frames:
        with Image.open(frame) as src:
            if src.size != (1280, 720):
                raise ValueError(f"Unexpected canvas in {frame.name}")
            keyed = key_magenta(src.convert("RGB").crop(WINDOW))
        output = DEST / (frame.stem + ".webp")
        temporary = output.with_suffix(".tmp")
        keyed.save(temporary, format="WEBP", quality=93, method=4, alpha_quality=100)
        temporary.replace(output)


if __name__ == "__main__":
    main()

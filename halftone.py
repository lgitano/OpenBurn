"""
OpenBurn - Halftone & Floyd-Steinberg Error-Diffusion Dithering
Converts 8-bit grayscale QImages into crisp 1-bit dithered bitmaps so diode
and CO2 lasers achieve high-contrast photo engravings without grayscale banding.
"""

from PySide6.QtGui import QImage, qRgb

def floyd_steinberg_dither(gray_img: QImage) -> QImage:
    """Applies classic Floyd-Steinberg error-diffusion dithering to a Grayscale8 QImage."""
    w, h = gray_img.width(), gray_img.height()
    buf = [[float(gray_img.pixelColor(x, y).red()) for x in range(w)] for y in range(h)]
    out = QImage(w, h, QImage.Format_Grayscale8)

    for y in range(h):
        for x in range(w):
            old_val = buf[y][x]
            new_val = 255.0 if old_val >= 128.0 else 0.0
            err = old_val - new_val
            out.setPixel(x, y, qRgb(int(new_val), int(new_val), int(new_val)))

            if x + 1 < w:
                buf[y][x + 1] += err * (7.0 / 16.0)
            if y + 1 < h:
                if x > 0:
                    buf[y + 1][x - 1] += err * (3.0 / 16.0)
                buf[y + 1][x] += err * (5.0 / 16.0)
                if x + 1 < w:
                    buf[y + 1][x + 1] += err * (1.0 / 16.0)

    return out


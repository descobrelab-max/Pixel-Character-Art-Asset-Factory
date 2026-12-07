"""Background keying: remove a solid background colour, despill, erode alpha.

The input art is expected to sit on a uniform, contrasting background
(magenta ``#FF00FF`` by convention). Keying turns that background into real
alpha transparency:

* pixels close to the background colour become transparent;
* pixels far from it stay opaque;
* in-between pixels get partial alpha, and their RGB is "despilled"
  (the background colour contribution is divided out) so edges do not keep
  a coloured fringe;
* a 1 px alpha erosion (3x3 minimum filter) trims the last fringe pixels.
"""

import numpy as np
from PIL import Image, ImageFilter


def key_background(image, bg_color, tol_lo, tol_hi):
    """Remove a solid background colour from *image*.

    Parameters
    ----------
    image:
        Source image (any mode; converted to RGB first).
    bg_color:
        The background colour to remove, as an ``(R, G, B)`` sequence.
    tol_lo, tol_hi:
        Distance thresholds from the background colour. Pixels closer
        than ``tol_lo`` become fully transparent; pixels farther than
        ``tol_hi`` stay fully opaque; pixels in between get partial alpha
        with despill.

    Returns
    -------
    PIL.Image.Image
        An RGBA image with real alpha transparency.
    """
    rgb = np.asarray(image.convert("RGB")).astype(np.float32)
    bg = np.array(bg_color, dtype=np.float32)
    dist = np.sqrt(np.sum((rgb - bg) ** 2, axis=2))
    alpha = np.clip((dist - tol_lo) / (tol_hi - tol_lo), 0, 1)
    # Despill: for semi-transparent edge pixels, remove the background
    # colour contribution so the remaining RGB is the true sprite colour.
    true_rgb = rgb.copy()
    partial = (alpha > 0.01) & (alpha < 0.99)
    true_rgb[partial] = (rgb[partial] - (1 - alpha[partial, None]) * bg) / alpha[partial, None]
    rgba = np.dstack([np.clip(true_rgb, 0, 255).astype(np.uint8),
                      (alpha * 255).astype(np.uint8)])
    arr = np.array(Image.fromarray(rgba, "RGBA"))
    # 1 px alpha erosion: trims the last fringe of background-coloured edge.
    arr[:, :, 3] = np.asarray(Image.fromarray(arr[:, :, 3]).filter(ImageFilter.MinFilter(3)))
    return Image.fromarray(arr, "RGBA")

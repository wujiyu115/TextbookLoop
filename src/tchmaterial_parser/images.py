# -*- coding: utf-8 -*-
"""Docker 版封面图像处理。"""

from PIL import Image, ImageOps


def fit_cover_image(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    """按原始比例将封面居中放入透明画布。"""
    cover = ImageOps.exif_transpose(image).convert("RGBA")
    cover.thumbnail(size, Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", size, (0, 0, 0, 0))
    canvas.alpha_composite(cover, ((size[0] - cover.width) // 2, (size[1] - cover.height) // 2))
    return canvas

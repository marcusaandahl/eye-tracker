"""Generate printable A4 targets: AprilTags (tag36h11) and calibration checkerboards.

Run:  uv run tools/make_targets.py      -> tools/targets/*.pdf   (uses the workspace: et_real.tags)

Print at 100 % / "actual size" (not "fit to page"). Each page has a 100 mm scale bar:
measure it after printing; the real tag/square size is what you measure, not what is written.
"""

from pathlib import Path

import cv2
from et_core.protocol import Target
from et_real.tags import tag_image
from PIL import Image, ImageDraw, ImageFont

DPI = 300
A4_MM = (210, 297)
OUT = Path(__file__).resolve().parent / "targets"
DICT = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)


def mm(v: float) -> int:
    return round(v / 25.4 * DPI)


def page(landscape: bool = False) -> Image.Image:
    w, h = A4_MM[::-1] if landscape else A4_MM
    return Image.new("L", (mm(w), mm(h)), 255)


def font(size_mm: float) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    try:
        return ImageFont.truetype("Helvetica.ttc", mm(size_mm))
    except OSError:
        return ImageFont.load_default()


def scale_bar(img: Image.Image, x_mm: float, y_mm: float) -> None:
    d = ImageDraw.Draw(img)
    x, y = mm(x_mm), mm(y_mm)
    d.rectangle([x, y, x + mm(100), y + mm(1.5)], fill=0)
    for t in range(0, 101, 10):
        d.line([x + mm(t), y - mm(2), x + mm(t), y + mm(1.5)], fill=0, width=3)
    d.text((x, y + mm(3)), "100 mm - measure after printing", fill=0, font=font(3.5))


def tag(tag_id: int, side_mm: float) -> Image.Image:
    px = mm(side_mm)
    return Image.fromarray(cv2.aruco.generateImageMarker(DICT, tag_id, px))


def tags_page(ids: list[int], side_mm: float, cols: int) -> Image.Image:
    img = page()
    d = ImageDraw.Draw(img)
    gap = 15
    rows = (len(ids) + cols - 1) // cols
    total_w = cols * side_mm + (cols - 1) * gap
    x0 = (A4_MM[0] - total_w) / 2
    y0 = 20
    for i, tid in enumerate(ids):
        r, c = divmod(i, cols)
        x, y = x0 + c * (side_mm + gap), y0 + r * (side_mm + gap + 8)
        img.paste(tag(tid, side_mm), (mm(x), mm(y)))
        d.text((mm(x), mm(y + side_mm + 2)), f"tag36h11 id {tid} - {side_mm:g} mm (black edge to edge)",
               fill=0, font=font(3.5))
    scale_bar(img, 20, min(y0 + rows * (side_mm + gap + 8) + 5, A4_MM[1] - 20))
    return img


def checkerboard_page(inner: tuple[int, int] = (9, 6), square_mm: float = 25) -> Image.Image:
    img = page(landscape=True)
    d = ImageDraw.Draw(img)
    nx, ny = inner[0] + 1, inner[1] + 1
    x0 = (297 - nx * square_mm) / 2
    y0 = 12
    for r in range(ny):
        for c in range(nx):
            if (r + c) % 2 == 0:
                x, y = x0 + c * square_mm, y0 + r * square_mm
                d.rectangle([mm(x), mm(y), mm(x + square_mm) - 1, mm(y + square_mm) - 1], fill=0)
    d.text((mm(x0), mm(y0 + ny * square_mm + 3)),
           f"checkerboard {inner[0]}x{inner[1]} inner corners, {square_mm:g} mm squares - tape flat to something rigid",
           fill=0, font=font(3.5))
    scale_bar(img, x0, y0 + ny * square_mm + 12)
    return img


def small_checkerboards_page(inner: tuple[int, int] = (9, 6), squares_mm: tuple[float, ...] = (2, 3, 4)) -> Image.Image:
    """Three small boards for the eye camera (~5 cm away; DECISIONS 76). Try which one
    the camera sees sharp and whole, cut it out and glue it flat to card or glass."""
    img = page()
    d = ImageDraw.Draw(img)
    nx, ny = inner[0] + 1, inner[1] + 1
    y = 20.0
    for sq in squares_mm:
        x0 = (A4_MM[0] - nx * sq) / 2
        for r in range(ny):
            for c in range(nx):
                if (r + c) % 2 == 0:
                    x, yy = x0 + c * sq, y + r * sq
                    d.rectangle([mm(x), mm(yy), mm(x + sq) - 1, mm(yy + sq) - 1], fill=0)
        d.text((mm(x0), mm(y + ny * sq + 2)),
               f"{inner[0]}x{inner[1]} inner corners, {sq:g} mm squares ({nx * sq:g} x {ny * sq:g} mm)",
               fill=0, font=font(3))
        y += ny * sq + 22
    scale_bar(img, 55, y)
    return img


def single_small_checkerboard_page(inner: tuple[int, int] = (9, 6), square_mm: float = 4) -> Image.Image:
    """One small board in the middle of the page, with a horizontal AND a vertical
    100 mm bar, so you can check the print is scaled the same both ways."""
    img = page()
    d = ImageDraw.Draw(img)
    nx, ny = inner[0] + 1, inner[1] + 1
    x0, y0 = (A4_MM[0] - nx * square_mm) / 2, 60.0
    for r in range(ny):
        for c in range(nx):
            if (r + c) % 2 == 0:
                x, y = x0 + c * square_mm, y0 + r * square_mm
                d.rectangle([mm(x), mm(y), mm(x + square_mm) - 1, mm(y + square_mm) - 1], fill=0)
    d.text((mm(x0), mm(y0 + ny * square_mm + 3)),
           f"{inner[0]}x{inner[1]} inner corners, {square_mm:g} mm squares - glue flat, keep a white border",
           fill=0, font=font(3))
    scale_bar(img, 55, 150)
    vx, vy = mm(30), mm(110)  # vertical bar, same ticks
    d.rectangle([vx, vy, vx + mm(1.5), vy + mm(100)], fill=0)
    for t in range(0, 101, 10):
        d.line([vx - mm(2), vy + mm(t), vx + mm(1.5), vy + mm(t)], fill=0, width=3)
    d.text((vx + mm(4), vy + mm(48)), "100 mm", fill=0, font=font(3.5))
    return img


def target_tag_page(target: Target, side_mm: float = 80) -> Image.Image:
    """One target per A4 page: the tag with its fixation dot at the centre (DECISIONS 85)."""
    img = page()
    d = ImageDraw.Draw(img)
    x, y = (A4_MM[0] - side_mm) / 2, 60
    img.paste(Image.fromarray(tag_image(target.tag_id, mm(side_mm), dot=True)), (mm(x), mm(y)))
    d.text((mm(max(x - 20, 12)), mm(y - 25)), f"{target.distance_m:g} m board - {target.name} (grid position {target.grid_pos})",
           fill=0, font=font(6))
    d.text((mm(max(x - 20, 12)), mm(y + side_mm + 6)),
           f"tag36h11 id {target.tag_id} - {side_mm:g} mm black edge to black edge - look at the dot",
           fill=0, font=font(3.5))
    scale_bar(img, 55, y + side_mm + 30)
    return img


def save_pages(pages: list[Image.Image], name: str) -> None:
    OUT.mkdir(exist_ok=True)
    path = OUT / name
    pages[0].save(path, "PDF", resolution=DPI, save_all=True, append_images=pages[1:])
    print(f"wrote {path}")


def save_pdf(img: Image.Image, name: str) -> None:
    OUT.mkdir(exist_ok=True)
    path = OUT / name
    img.save(path, "PDF", resolution=DPI)
    print(f"wrote {path}")


if __name__ == "__main__":
    save_pdf(tags_page([0], 170, 1), "tag_large_170mm_id0.pdf")          # for 2-3 m
    save_pdf(tags_page([1, 2, 3, 4], 80, 2), "tags_medium_80mm_id1-4.pdf")  # for 0.5-1.5 m
    save_pdf(checkerboard_page(), "checkerboard_9x6_25mm.pdf")              # scene camera lens calibration
    save_pdf(small_checkerboards_page(), "checkerboards_9x6_2-3-4mm.pdf")   # eye camera lens calibration (~5 cm)
    save_pdf(single_small_checkerboard_page(), "checkerboard_9x6_4mm.pdf")  # eye camera, 4 mm board only
    save_pages([target_tag_page(Target(1.0, pos)) for pos in range(9)], "targets_1m_ids9-17_80mm.pdf")  # 1 m board
    # The rest of the targets (#6): 170 mm at 2-3 m. 0.5 m dropped (DECISIONS 139).
    save_pages([target_tag_page(Target(2.0, pos), 170) for pos in range(9)], "targets_2m_ids18-26_170mm.pdf")
    save_pages([target_tag_page(Target(3.0, pos), 170) for pos in range(9)], "targets_3m_ids27-35_170mm.pdf")

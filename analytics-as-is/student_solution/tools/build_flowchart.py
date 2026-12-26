"""Draw the check_env.c flowchart as a PNG for the semester 1 worksheet."""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "sem1" / "blok-shema.png"

W, H = 1500, 1720
CX = 400

INK = (38, 50, 56)
WHITE = (255, 255, 255)
YELLOW = (255, 242, 204)
BLUE = (218, 232, 252)
GREEN = (213, 232, 212)
RED = (248, 206, 204)


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    name = "arialbd.ttf" if bold else "arial.ttf"
    return ImageFont.truetype(str(Path(r"C:\Windows\Fonts") / name), size)


F_TITLE = font(34, True)
F_BOX = font(27)
F_DECISION = font(27)
F_LABEL = font(25, True)
F_CAPTION = font(22)


def arrow(draw: ImageDraw.ImageDraw, start: tuple[int, int], end: tuple[int, int]) -> None:
    draw.line([start, end], fill=INK, width=4)
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length
    px, py = -uy, ux
    head = 18
    base = (end[0] - ux * head, end[1] - uy * head)
    draw.polygon(
        [
            end,
            (base[0] + px * head * 0.55, base[1] + py * head * 0.55),
            (base[0] - px * head * 0.55, base[1] - py * head * 0.55),
        ],
        fill=INK,
    )


def box(
    draw: ImageDraw.ImageDraw,
    bounds: tuple[int, int, int, int],
    text: str,
    fill: tuple[int, int, int],
    *,
    rounded: bool = True,
) -> None:
    if rounded:
        draw.rounded_rectangle(bounds, radius=18, fill=fill, outline=INK, width=4)
    else:
        draw.rectangle(bounds, fill=fill, outline=INK, width=4)
    cx = (bounds[0] + bounds[2]) // 2
    cy = (bounds[1] + bounds[3]) // 2
    draw.multiline_text(
        (cx, cy), text, font=F_BOX, fill=INK, anchor="mm", align="center", spacing=5
    )


def diamond(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    width: int,
    height: int,
    text: str,
) -> None:
    points = [
        (cx, cy - height // 2),
        (cx + width // 2, cy),
        (cx, cy + height // 2),
        (cx - width // 2, cy),
    ]
    draw.polygon(points, fill=YELLOW)
    draw.line(points + [points[0]], fill=INK, width=4, joint="curve")
    draw.multiline_text(
        (cx, cy), text, font=F_DECISION, fill=INK, anchor="mm", align="center", spacing=5
    )


def label(draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str) -> None:
    x, y = xy
    bbox = draw.textbbox((x, y), text, font=F_LABEL, anchor="mm")
    draw.rounded_rectangle(
        (bbox[0] - 8, bbox[1] - 4, bbox[2] + 8, bbox[3] + 4),
        radius=6,
        fill=WHITE,
    )
    draw.text((x, y), text, font=F_LABEL, fill=INK, anchor="mm")


def main() -> None:
    image = Image.new("RGB", (W, H), WHITE)
    draw = ImageDraw.Draw(image)

    draw.text(
        (W // 2, 20),
        "Блок-схема check_env.c — порядок проверок",
        font=F_TITLE,
        fill=INK,
        anchor="ma",
    )

    # (top, height, text, left-branch label, right outcome)
    decisions = [
        (330, 150, 620, "scanf(...) вернул 4 числа?", "да", "нет",
         "ERROR: need four numbers\nreturn 1"),
        (540, 170, 620, "docker == 0 или docker == 1,\nmemory >= 0, disk >= 0?", "да", "нет",
         "ERROR\nreturn 1"),
        (770, 150, 620, "docker == 0?", "нет", "да",
         "NOT READY: no docker\nreturn 0"),
        (970, 150, 620, "port < 1024 или\nport > 65535?", "нет", "да",
         "NOT READY: bad port\nreturn 0"),
        (1170, 150, 620, "memory < 4?", "нет", "да",
         "NOT READY: low memory\nreturn 0"),
        (1370, 150, 620, "disk < 10?", "нет", "да",
         "NOT READY: low disk\nreturn 0"),
    ]

    # Vertical arrows.
    arrow(draw, (CX, 140), (CX, 190))
    arrow(draw, (CX, 278), (CX, 330))
    for upper, lower in zip(decisions, decisions[1:]):
        arrow(draw, (CX, upper[0] + upper[1]), (CX, lower[0]))
    last_top, last_h, *_ = decisions[-1]
    arrow(draw, (CX, last_top + last_h), (CX, 1580))

    # Horizontal error / outcome arrows first, then the boxes.
    for top, height, width, _, _, _, _ in decisions:
        cy = top + height // 2
        arrow(draw, (CX + width // 2, cy), (810, cy))

    box(draw, (CX - 135, 78, CX + 135, 140), "Начало", GREEN)
    box(
        draw,
        (CX - 300, 190, CX + 300, 278),
        "Ввести docker, port, memory, disk\n(четыре целых числа)",
        BLUE,
        rounded=False,
    )

    for top, height, width, text, down_label, right_label, outcome in decisions:
        cy = top + height // 2
        diamond(draw, CX, cy, width, height, text)
        fill = RED if outcome.startswith("ERROR") else BLUE
        box(draw, (810, cy - 50, 1460, cy + 50), outcome, fill)
        label(draw, (760, cy - 28), right_label)
        if top != decisions[-1][0]:
            label(draw, (CX + 34, top + height + 30), down_label)
        else:
            label(draw, (CX + 34, top + height + 30), down_label)

    box(draw, (CX - 210, 1580, CX + 210, 1660), "READY → return 0", GREEN)

    draw.text(
        (W // 2, 1684),
        "Проверки идут сверху вниз; причина берётся по первой сработавшей проверке.",
        font=F_CAPTION,
        fill=(80, 90, 96),
        anchor="ma",
    )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    image.save(OUT)
    print(f"saved {OUT} ({W}x{H})")


if __name__ == "__main__":
    main()

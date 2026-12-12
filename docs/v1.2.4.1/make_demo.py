"""Render the same Rich Text input with two DynamicFont versions.

Usage:
    python make_demo.py --old DIR --new DIR
    python make_demo.py --old DIR --new DIR --out rich_text_parser.png

Each engine directory can contain an unpacked wheel or a flat extension.
The default font comes from the repository. Use --font to specify a font
when running this script outside the checkout.
"""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
DEFAULT_FONT = (
    HERE.parent.parent / "dynamic_font" / "assets" / "fonts" / "fallback"
    / "NotoSansCJK-Regular.ttc"
)
CASES = (
    (
        "Nested tags restore the outer style",
        "<[size=23];[color=(105,214,255)]={I won the <size(43)={JACKPOT}> !!!}>",
    ),
    (
        "noeffect prints tag syntax literally",
        "<noeffect={<size(43)={JACKPOT}>}>",
    ),
)


def start_pygame():
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
    import pygame

    pygame.display.init()
    pygame.display.set_mode((1, 1))
    pygame.font.init()
    return pygame


def render_cases(engine_dir, font_path, out_dir):
    sys.path.insert(0, engine_dir)
    pygame = start_pygame()
    import dynamic_font as df

    engine = df.DynamicFont(font_path, fallback_name=font_path)
    for index, (_, text) in enumerate(CASES):
        surface = engine.render(text, 29, (240, 244, 251))
        pygame.image.save(surface, out_dir / f"{index}.png")
    print(df.get_engine_version(), df.__file__, flush=True)


def compose(out, renders):
    pygame = start_pygame()
    import pygame.freetype

    pygame.freetype.init()
    fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"

    def ui_font(filename, family, size):
        path = fonts / filename
        if path.is_file():
            return pygame.freetype.Font(str(path), size)
        return pygame.freetype.SysFont(family, size)

    title = ui_font("seguisb.ttf", "segoeuisemibold", 18)
    heading = ui_font("seguisb.ttf", "segoeuisemibold", 15)
    body = ui_font("segoeui.ttf", "segoeui", 14)
    code = pygame.freetype.SysFont("jetbrainsmono,consolas,dejavusansmono", 13)

    # Match the comparison card in docs/v1.2.4/07_fixes_before_after.png.
    bg, card, edge = (13, 15, 20), (22, 25, 33), (44, 49, 61)
    rows = ((17, 20, 27), (14, 16, 22))
    title_color, muted, text_color = (230, 233, 240), (120, 128, 145), (200, 205, 215)
    old_color, new_color = (240, 110, 100), (110, 210, 130)
    pad, label_width, column_width, row_height = 28, 430, 420, 104
    title_height, header_height = 52, 40
    width = 2 * pad + label_width + 2 * column_width
    height = 2 * pad + title_height + header_height + len(CASES) * row_height
    image = pygame.Surface((width, height))
    image.fill(bg)
    frame = pygame.Rect(pad, pad, width - 2 * pad, height - 2 * pad)
    pygame.draw.rect(image, card, frame, border_radius=12)

    for index, color in enumerate(((255, 95, 87), (254, 188, 46), (40, 200, 64))):
        pygame.draw.circle(image, color, (frame.x + 22 + index * 20, frame.y + 26), 6)
    title_text = "Rich Text parser fixes"
    title.render_to(image, (frame.x + 90, frame.y + 16), title_text, title_color)
    body.render_to(image, (frame.x + 100 + title.get_rect(title_text).width, frame.y + 20),
                   "same input, same fonts", muted)

    header_y = frame.y + title_height
    old_x = frame.x + label_width
    new_x = old_x + column_width
    pygame.draw.rect(image, (18, 21, 28), (frame.x + 1, header_y + 1, frame.w - 2, header_height - 1))
    heading.render_to(image, (frame.x + 22, header_y + 12), "Bug", muted)
    heading.render_to(image, (old_x + 22, header_y + 12), "v1.2.4 — before", old_color)
    heading.render_to(image, (new_x + 22, header_y + 12), "v1.2.4.1 — after", new_color)

    for index, (name, text) in enumerate(CASES):
        y = header_y + header_height + index * row_height
        pygame.draw.rect(image, rows[index % len(rows)], (frame.x + 1, y, frame.w - 2, row_height))
        body.render_to(image, (frame.x + 22, y + 18), name, text_color)
        code_width = label_width - 44
        remaining = text
        line_y = y + 46
        while remaining:
            end = len(remaining)
            while code.get_rect(remaining[:end]).width > code_width:
                end -= 1
            if end < len(remaining):
                wrap = remaining.rfind(" ", 0, end)
                if wrap > 0:
                    end = wrap
            code.render_to(image, (frame.x + 22, line_y), remaining[:end], muted)
            remaining = remaining[end:].lstrip()
            line_y += 17

        for x, folder in zip((old_x, new_x), renders):
            surface = pygame.image.load(folder / f"{index}.png").convert_alpha()
            surface = surface.subsurface(surface.get_bounding_rect())
            if surface.get_width() > column_width - 44 or surface.get_height() > row_height - 16:
                raise ValueError(f"Render {index} does not fit its panel: {surface.get_size()}")
            image.blit(surface, (x + 22, y + (row_height - surface.get_height()) // 2))

    for y in (header_y, header_y + header_height):
        pygame.draw.line(image, edge, (frame.x, y), (frame.right - 1, y))
    for x in (old_x, new_x):
        pygame.draw.line(image, edge, (x, header_y), (x, frame.bottom - 1))
    pygame.draw.rect(image, edge, frame, width=1, border_radius=12)
    # Clear the outer corners painted by the square row fills.
    mask = pygame.Surface(image.get_size(), pygame.SRCALPHA)
    mask.fill((*bg, 255))
    pygame.draw.rect(mask, (0, 0, 0, 0), frame, border_radius=12)
    image.blit(mask, (0, 0))

    out.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(image, out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old", type=Path)
    parser.add_argument("--new", type=Path)
    parser.add_argument("--font", type=Path, default=DEFAULT_FONT)
    parser.add_argument("--out", type=Path, default=HERE / "rich_text_parser.png")
    parser.add_argument("--render", nargs=3, metavar=("ENGINE", "FONT", "OUT"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.render:
        engine, font, out = args.render
        render_cases(engine, font, Path(out))
        return
    if args.old is None or args.new is None:
        parser.error("--old and --new are required")
    if not args.font.is_file():
        parser.error(f"font file does not exist: {args.font}")

    with tempfile.TemporaryDirectory(prefix="dynamicfont-demo-") as temp:
        renders = []
        for name, engine in (("old", args.old), ("new", args.new)):
            folder = Path(temp) / name
            folder.mkdir()
            subprocess.run(
                [sys.executable, "-B", str(Path(__file__).resolve()), "--render",
                 str(engine.resolve()), str(args.font.resolve()), str(folder)],
                check=True,
            )
            renders.append(folder)
        compose(args.out, renders)


if __name__ == "__main__":
    main()

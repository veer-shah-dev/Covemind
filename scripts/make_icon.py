"""
Generate the Covemind app icon (desktop/assets/icon.png and icon.ico).

The mark is a cove: an open, glowing arc (a sheltered harbour, which also reads as a "C")
around a small light, the assistant that lives inside it.

    python scripts/make_icon.py
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "desktop" / "assets"
SITE = ROOT / "site"

BG = (10, 15, 26, 255)
CYAN = (34, 211, 238, 255)
GLOW = (34, 211, 238, 150)
CORE = (224, 250, 255, 255)


def render(size: int = 1024) -> Image.Image:
    s = size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle([s * 0.03, s * 0.03, s * 0.97, s * 0.97], radius=s * 0.2, fill=BG)

    box = [s * 0.2, s * 0.2, s * 0.8, s * 0.8]
    width = int(s * 0.085)
    # Arc opens to the right (the mouth of the cove). PIL angles: 0 = 3 o'clock, clockwise.
    start, end = 40, 320

    glow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.arc(box, start, end, fill=GLOW, width=int(width * 1.8))
    gd.ellipse([s * 0.44, s * 0.44, s * 0.56, s * 0.56], fill=GLOW)
    glow = glow.filter(ImageFilter.GaussianBlur(s * 0.03))
    img.alpha_composite(glow)

    d = ImageDraw.Draw(img)
    d.arc(box, start, end, fill=CYAN, width=width)
    # Rounded ends on the arc.
    import math
    r = (box[2] - box[0]) / 2 - width / 2
    cx = cy = s / 2
    for ang in (start, end):
        x = cx + r * math.cos(math.radians(ang))
        y = cy + r * math.sin(math.radians(ang))
        d.ellipse([x - width / 2, y - width / 2, x + width / 2, y + width / 2], fill=CYAN)
    d.ellipse([s * 0.455, s * 0.455, s * 0.545, s * 0.545], fill=CORE)
    return img


def main() -> None:
    big = render(1024)
    png = big.resize((512, 512), Image.LANCZOS)
    png.save(ASSETS / "icon.png")
    big.save(ASSETS / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    if SITE.exists():
        big.resize((256, 256), Image.LANCZOS).save(SITE / "icon.png")
    print("icon written")


if __name__ == "__main__":
    main()

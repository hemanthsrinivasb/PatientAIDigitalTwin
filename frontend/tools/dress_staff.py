"""Work clothes for the staff scenes, recoloured from the MakeHuman outfits (CC0) already in public/avatars.

    python frontend/tools/dress_staff.py        (needs Pillow and numpy)
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1] / "public" / "avatars" / "textures"


def tint(light, colour):
    """Cloth of one colour that keeps the folds and seams of the original."""
    return np.clip(light[..., None] * np.array(colour, float), 0, 255)


def near(mask, reach):
    return np.asarray(Image.fromarray((mask * 255).astype("uint8")).filter(ImageFilter.MaxFilter(reach * 2 + 1))) > 0


def dress(source, target, top, legs, shirt=None):
    image = np.asarray(Image.open(ROOT / f"{source}.webp").convert("RGB"), float)
    r, g, b = image[..., 0], image[..., 1], image[..., 2]
    light, spread = image.mean(-1), image.max(-1) - image.min(-1)
    # Denim lies on known islands; its pale patches have hardly any colour, so shape matters more than hue.
    denim = (b > r * 1.12) & (b > g * 1.02) & (light > 25)
    denim |= (light > 95) & (b >= r) & np.isin(source[-2:], ["03", "05"])
    grey = (spread < 26) & (light > 28) & ~denim
    folds = lambda mask, low, high: np.interp(light, np.percentile(light[mask], [3, 97]) if mask.any() else [0, 1], [low, high])
    out = np.zeros_like(image)
    if shirt is None:                                   # one top and trousers
        body = ~denim
        out[body] = tint(folds(body, 0.72, 1.0), top)[body]
    else:                                               # a jacket over a shirt
        body = ~denim & ~grey
        out[body] = shirt
        stripes = grey & near((r > g * 1.6) & (light > 20), 7)   # pale stripes lie between red ones
        out[grey] = tint(folds(grey, 0.9, 1.0), top)[grey]
        out[stripes] = shirt
    out[denim] = tint(folds(denim, 0.6, 1.0), legs)[denim]
    Image.fromarray(out.astype("uint8")).save(ROOT / f"{target}.webp", quality=88, method=6)


if __name__ == "__main__":
    dress("male_casualsuit05", "staff-coat", (255, 255, 255), (44, 46, 72), (58, 148, 150))
    dress("male_casualsuit05", "staff-pharmacy", (250, 252, 255), (50, 54, 62), (92, 84, 190))
    dress("male_casualsuit03", "staff-office", (196, 194, 236), (38, 38, 62))
    # The T-shirts have a flat colour each, so any colour that is not denim is the top.
    for source, target in (("female_casualsuit01-d6467c", "staff-scrubs-f"), ("male_casualsuit06-e0528a", "staff-scrubs-m")):
        dress(source, target, (46, 158, 160), (36, 124, 130))

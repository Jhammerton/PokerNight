"""Build upright synthetic deck scenes and binary corner templates for browser evaluation."""

import argparse
import json
from pathlib import Path
from random import Random

from matplotlib import get_data_path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONTS = Path(get_data_path()) / "fonts/ttf"
RANKS = "23456789TJQKA"
SUITS = dict(zip("cdhs", "♣♦♥♠", strict=True))
SETS = {
    "reference": ["DejaVuSans", "DejaVuSerif-Bold", "DejaVuSansMono"],
    "calibration": ["DejaVuSans-Bold", "DejaVuSerif-Italic"],
    "test": ["DejaVuSerif", "DejaVuSansMono-Bold", "STIXGeneral"],
}


def mark(label):
    return SUITS.get(label, "10" if label == "T" else label)


def font(style, size):
    return ImageFont.truetype(str(FONTS / (style + ".ttf")), size)


def templates():
    output = {}
    for label in RANKS + "cdhs":
        patterns = []
        for style in SETS["reference"]:
            image = Image.new("L", (100, 100))
            ImageDraw.Draw(image).text((5, 4), mark(label), font=font(style, 42), fill=255)
            glyph = image.crop(image.getbbox())
            small = glyph.resize((16, 20), Image.Resampling.NEAREST)
            patterns.append("".join("1" if v > 110 else "0" for v in small.get_flattened_data()))
        output[label] = patterns
    return output


def scene(style, rng, condition):
    cards = rng.sample([r + s for r in RANKS for s in SUITS], rng.choice((2, 3, 5)))
    width = 142 * len(cards) + 20
    canvas = Image.new("RGB", (width, 216), (rng.randint(12, 59), rng.randint(55, 110), 65))
    truth = []
    for i, code in enumerate(cards):
        face = Image.new("RGBA", (110, 158))
        draw = ImageDraw.Draw(face)
        draw.rounded_rectangle((0, 0, 109, 157), radius=6, fill=(246, 243, 231, 255))
        ink = "#a82936" if code[1] in "dh" else "#202831"
        offset = rng.randint(5, 9)
        for label, y, size in [(code[0], 7, 27), (code[1], 34, 22), (code[1], 75, 42)]:
            draw.text(
                (offset if y < 40 else 40, y),
                mark(label),
                font=font(style, size),
                anchor="lt",
                fill=ink,
            )
        if condition == "glare" and rng.random() < 0.7:
            veil = Image.new("RGBA", face.size)
            ImageDraw.Draw(veil).polygon(
                [(0, 8), (13, 5), (43, 64), (29, 68)], fill=(255, 255, 255, 195)
            )
            face = Image.alpha_composite(face, veil)
        if condition == "occlusion" and rng.random() < 0.65:
            draw.rectangle((0, 25, 26, rng.randint(36, 53)), fill="#526359")
        rotated = face.rotate(rng.uniform(-9, 9), Image.Resampling.BICUBIC, expand=True)
        x = 8 + 142 * i
        y = rng.randint(9, 27)
        canvas.paste(rotated, (x, y), rotated)
        truth.append({"card": code, "cx": x + rotated.width / 2, "cy": y + rotated.height / 2})
    return canvas.filter(ImageFilter.GaussianBlur(rng.uniform(0.1, 0.65))), truth


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "runs/vision")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    asset = ROOT / "web/src/glyphs.json"
    asset.write_text(json.dumps(templates(), separators=(",", ":")) + "\n", encoding="utf8")
    records = []
    for split_id, split in enumerate(("calibration", "test")):
        for i, style in enumerate(SETS[split]):
            for j, condition in enumerate(("clear", "glare", "occlusion")):
                session = 1000 * (split_id + 1) + 100 * i + j
                rng = Random(session)
                for capture in range(16):
                    image, truth = scene(style, rng, condition)
                    name = f"{session}-{capture}.gray"
                    (args.out / name).write_bytes(image.convert("L").tobytes())
                    records.append(
                        dict(
                            split=split,
                            deck=style,
                            session=session,
                            condition=condition,
                            file=name,
                            width=image.width,
                            height=image.height,
                            truth=truth,
                        )
                    )
    (args.out / "manifest.json").write_text(json.dumps(records), encoding="utf8")
    image, truth = scene(SETS["test"][0], Random(817), "clear")
    image.save(ROOT / "web/public/sample-cards.jpg", quality=93)
    print(len(records), "synthetic scenes; sample cards:", [r["card"] for r in truth])


if __name__ == "__main__":
    main()

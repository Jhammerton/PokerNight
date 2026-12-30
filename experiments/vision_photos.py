"""Prepare local single-card and optional multi-card evaluation manifests."""

import argparse
import json
from pathlib import Path

from PIL import Image, ImageOps

from .vision_data import RANKS

SCENES = [
    "2s 8s As Ad",
    "6s Ad As Ks",
    "2s 8s As Ad",
    "2s 8s As Ad",
    "2s 8s As Ad",
    "7c Ad Qs 4s 7h 4h Ks",
    "Kc 7c 7h 4h Ad 4s Qs",
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--scenes", type=Path)
    parser.add_argument("--out", type=Path, default=Path("runs/physical"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    records = []
    for rank in RANKS:
        for suit in ("clubs", "diamonds", "hearts", "spades"):
            code = rank + suit[0]
            path = args.source / (("10" if rank == "T" else rank) + suit + ".jpg")
            with Image.open(path) as photo:
                image = ImageOps.exif_transpose(photo).convert("L")
                image.thumbnail((1200, 1200))
                (args.out / f"{code}.gray").write_bytes(image.tobytes())
                records.append(
                    dict(file=f"{code}.gray", width=image.width, height=image.height, card=code)
                )
    if args.scenes:
        for i, cards in enumerate(SCENES, 1):
            with Image.open(args.scenes / f"Cards_{i}.jpg") as photo:
                image = ImageOps.exif_transpose(photo).convert("L")
                image.thumbnail((1200, 1200))
                name = f"scene-{i}.gray"
                (args.out / name).write_bytes(image.tobytes())
                records.append(dict(file=name, width=image.width, height=image.height, card=cards))
    (args.out / "photos.json").write_text(json.dumps(records), encoding="utf8")


if __name__ == "__main__":
    main()

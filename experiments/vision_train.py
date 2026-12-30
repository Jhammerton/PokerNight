"""Fit a compact rank/suit classifier for normalized binary card indices on CPU."""

import json
from pathlib import Path
from random import Random

import torch
from PIL import Image, ImageDraw, ImageFilter
from torch import nn

from .vision_data import RANKS, SETS, font, mark

LABELS = RANKS + "cdhs"


def samples(per_class):
    rng = Random(805)
    data = bytearray()
    for label in LABELS:
        for _ in range(per_class):
            image = Image.new("L", (96, 96))
            face = font(rng.choice(SETS["reference"]), rng.randint(19, 52))
            draw = ImageDraw.Draw(image)
            if label == "T" and rng.random() < 0.45:
                draw.rectangle((12, 12, 18, 63), fill=255)
                draw.rounded_rectangle((23, 12, 45, 63), radius=10, outline=255, width=6)
            elif label == "3" and rng.random() < 0.45:
                draw.line([(10, 13), (39, 13), (21, 34)], fill=255, width=6)
                draw.arc((6, 30, 42, 65), -110, 167, fill=255, width=6)
            elif label == "c" and rng.random() < 0.5:
                for x, y in [(32, 20), (19, 39), (45, 39)]:
                    draw.ellipse((x - 13, y - 13, x + 13, y + 13), fill=255)
                draw.polygon([(32, 32), (24, 62), (40, 62)], fill=255)
            else:
                draw.text((8, 8), mark(label), font=face, fill=255, anchor="lt")
            image = image.rotate(rng.uniform(-7, 7), Image.Resampling.BILINEAR)
            crop = image.crop(image.getbbox())
            h = rng.randint(10, 31)
            w = max(5, round(h * crop.width / crop.height * rng.uniform(0.8, 1.2)))
            crop = crop.resize((w, h), Image.Resampling.BILINEAR)
            crop = crop.filter(ImageFilter.GaussianBlur(rng.uniform(0, 0.65)))
            cut = rng.randint(60, 165)
            mask = crop.point(lambda v, threshold=cut: int(v >= threshold))
            if mask.getbbox():
                mask = mask.crop(mask.getbbox())
            data.extend(mask.resize((16, 20), Image.Resampling.NEAREST).tobytes())
    inputs = torch.frombuffer(data, dtype=torch.uint8).float().reshape(-1, 320)
    targets = torch.arange(len(LABELS)).repeat_interleave(per_class)
    return inputs, targets


def main():
    torch.manual_seed(805)
    torch.set_num_threads(1)
    x, y = samples(320)
    model = nn.Sequential(nn.Linear(320, 48), nn.ReLU(), nn.Linear(48, len(LABELS)))
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.003)
    for _ in range(24):
        for batch in torch.randperm(len(y)).split(128):
            logits = model(x[batch])
            loss = nn.functional.cross_entropy(logits, y[batch])
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
    layers = []
    for layer in (model[0], model[2]):
        scale = layer.weight.detach().abs().max().item() / 127
        weights = (layer.weight.detach() / scale).round().int().tolist()
        layers.append(dict(scale=scale, weights=weights, bias=layer.bias.detach().tolist()))
    out = Path("web/src/vision-model.json")
    out.write_text(
        json.dumps(dict(labels=LABELS, layers=layers), separators=(",", ":")) + "\n",
        encoding="utf8",
    )


if __name__ == "__main__":
    main()

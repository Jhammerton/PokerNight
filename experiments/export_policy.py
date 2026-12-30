"""Export the first seed's final full-action self-play network as numeric data."""

import hashlib
import json
from pathlib import Path

from pokernight.training.heads_up import FEATURES, SLOTS
from pokernight.training.reinforce import load_player


def main():
    path = Path("runs/learning/full-101-8192.pt")
    player = load_player(path)
    weights = player.model.state_dict()
    payload = {
        "checkpoint": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "features": FEATURES,
        "slots": SLOTS,
        "layers": [
            {
                "weights": weights[f"network.{i}.weight"].tolist(),
                "bias": weights[f"network.{i}.bias"].tolist(),
            }
            for i in (0, 2, 4)
        ],
    }
    output = Path("src/pokernight/review/full-101.json")
    output.write_text(json.dumps(payload, separators=(",", ":")) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()

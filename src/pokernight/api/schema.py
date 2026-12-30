"""Write the client contract locally without starting a server or touching a database."""

import json
from pathlib import Path

from .main import app

if __name__ == "__main__":
    path = Path("runs/openapi.json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(app.openapi()), encoding="utf-8")

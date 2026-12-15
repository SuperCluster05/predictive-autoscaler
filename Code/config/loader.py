import tomllib
from pathlib import Path

with open(Path(__file__).parent / "settings.toml", "rb") as f:
    settings = tomllib.load(f)

"""Create bundled sample data for tasks and README demos."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "data" / "samples"


def create_sample_image(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (1600, 900), color=(30, 64, 120))
    draw = ImageDraw.Draw(img)
    draw.rectangle([80, 80, 1520, 820], outline=(255, 200, 80), width=8)
    draw.text((120, 120), "Distributed Task Queue — Sample Image", fill=(255, 255, 255))
    draw.text((120, 180), "Resize task demo input", fill=(200, 220, 255))
    img.save(path, format="PNG", optimize=True)


def create_sample_csv(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(
        {
            "region": ["North", "South", "East", "West", "Central", "North", "South", "East"],
            "revenue": [120_400, 98_200, 143_800, 87_500, 110_300, 125_000, 101_400, 150_200],
            "units_sold": [420, 380, 510, 290, 360, 440, 395, 530],
            "support_tickets": [12, 18, 9, 22, 15, 11, 20, 8],
        }
    )
    df.to_csv(path, index=False)


def main() -> None:
    create_sample_image(SAMPLES / "photo.png")
    create_sample_csv(SAMPLES / "sales.csv")
    print(f"Samples written to {SAMPLES}")


if __name__ == "__main__":
    main()

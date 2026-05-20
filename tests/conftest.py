"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest
from fakeredis import FakeRedis

from queue_engine.broker import Broker

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "data" / "samples"


@pytest.fixture
def fake_redis():
    client = FakeRedis(decode_responses=True)
    yield client
    client.flushall()


@pytest.fixture
def broker(fake_redis) -> Broker:
    b = Broker(redis_url="redis://localhost")
    b._redis = fake_redis
    return b


@pytest.fixture
def sample_paths(tmp_path):
    """Create minimal sample image and CSV in a temp directory."""
    import pandas as pd
    from PIL import Image, ImageDraw

    img_path = tmp_path / "photo.png"
    csv_path = tmp_path / "sales.csv"
    out_dir = tmp_path / "out"
    out_dir.mkdir()

    img = Image.new("RGB", (400, 300), color=(40, 80, 140))
    draw = ImageDraw.Draw(img)
    draw.text((20, 20), "test", fill=(255, 255, 255))
    img.save(img_path)

    pd.DataFrame(
        {"category": ["A", "B", "C"], "value": [10.5, 20.3, 15.7], "count": [1, 2, 3]}
    ).to_csv(csv_path, index=False)

    return {
        "image": img_path,
        "csv": csv_path,
        "out": out_dir,
    }

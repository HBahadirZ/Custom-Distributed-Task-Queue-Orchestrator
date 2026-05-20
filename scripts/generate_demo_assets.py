"""Generate committed README demo assets under docs/assets/."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))


def _import_create_samples():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "create_samples", ROOT / "scripts" / "create_samples.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ASSETS = ROOT / "docs" / "assets"
SAMPLES = ROOT / "data" / "samples"
WORK = ROOT / "data" / "demo_work"


def _ensure_samples() -> None:
    samples_mod = _import_create_samples()
    if not (SAMPLES / "photo.png").exists():
        samples_mod.create_sample_image(SAMPLES / "photo.png")
    if not (SAMPLES / "sales.csv").exists():
        samples_mod.create_sample_csv(SAMPLES / "sales.csv")


def generate_task_outputs() -> dict:
    from queue_engine.tasks import crunch_dataset, generate_pdf_report, resize_image

    WORK.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)

    before = SAMPLES / "photo.png"
    after = WORK / "photo_resized.jpg"
    resize_result = resize_image(str(before), str(after), max_side=800)

    pdf_path = WORK / "report.pdf"
    pdf_result = generate_pdf_report(
        str(SAMPLES / "sales.csv"),
        str(pdf_path),
        title="Regional Sales Report",
    )

    summary_path = WORK / "summary.json"
    crunch_result = crunch_dataset(str(SAMPLES / "sales.csv"), str(summary_path))

    return {
        "resize": resize_result,
        "pdf": pdf_result,
        "crunch": crunch_result,
        "paths": {
            "before": before,
            "after": after,
            "pdf": pdf_path,
            "summary": summary_path,
        },
    }


def copy_image_assets(paths: dict) -> None:
    from PIL import Image, ImageDraw

    before = Image.open(paths["before"])
    after = Image.open(paths["after"])
    before.save(ASSETS / "resize-before.png")
    after.save(ASSETS / "resize-after.png")

    max_h = max(before.height, after.height)
    combined = Image.new("RGB", (before.width + after.width + 40, max_h + 80), (245, 247, 250))
    draw = ImageDraw.Draw(combined)
    draw.text((10, 10), "Before", fill=(30, 30, 30))
    draw.text((before.width + 30, 10), "After (worker output)", fill=(30, 30, 30))
    combined.paste(before, (10, 50))
    combined.paste(after, (before.width + 30, 50))
    combined.save(ASSETS / "resize-before-after.png")


def copy_pdf_assets(pdf_path: Path) -> None:
    import shutil

    from PIL import Image, ImageDraw

    shutil.copy(pdf_path, ASSETS / "sample-report.pdf")
    try:
        import fitz  # pymupdf

        doc = fitz.open(pdf_path)
        page = doc.load_page(0)
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
        pix.save(str(ASSETS / "report-preview.png"))
        doc.close()
    except ImportError:
        img = Image.new("RGB", (600, 400), color=(240, 244, 248))
        draw = ImageDraw.Draw(img)
        draw.text((40, 180), "PDF generated — see sample-report.pdf", fill=(40, 60, 90))
        img.save(ASSETS / "report-preview.png")


def generate_chart(summary_path: Path) -> None:
    import matplotlib.pyplot as plt

    data = json.loads(summary_path.read_text(encoding="utf-8"))
    aggregates = data.get("aggregates", {})
    if not aggregates:
        return

    labels = list(aggregates.keys())[:6]
    means = [aggregates[k]["mean"] for k in labels]

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(labels, means, color="#1e3a5f")
    ax.set_title("Dataset column means (pandas crunch task)")
    ax.set_ylabel("Mean value")
    plt.tight_layout()
    fig.savefig(ASSETS / "crunch-summary-chart.png", dpi=120)
    plt.close(fig)


def write_json_assets(results: dict) -> None:
    summary_src = results["paths"]["summary"]
    shutil_copy = Path(summary_src).read_text(encoding="utf-8")
    (ASSETS / "crunch-summary.json").write_text(shutil_copy, encoding="utf-8")

    api_responses = {
        "submit": {
            "status_code": 202,
            "body": {
                "task_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
                "status": "PENDING",
            },
        },
        "poll_started": {
            "task_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
            "status": "STARTED",
            "task_path": "queue_engine.tasks.resize_image",
        },
        "poll_success": {
            "task_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
            "status": "SUCCESS",
            "result": results["resize"],
        },
    }
    (ASSETS / "api-responses.json").write_text(
        json.dumps(api_responses, indent=2), encoding="utf-8"
    )

    failure = {
        "task_id": "dead-beef-0000-0000-0000-000000000001",
        "status": "FAILURE",
        "task_path": "queue_engine.tasks.fail_on_purpose",
        "error": "Intentional failure for demo",
        "traceback": (
            "Traceback (most recent call last):\n  ...\nRuntimeError: Intentional failure for demo"
        ),
    }
    (ASSETS / "failure-response.json").write_text(json.dumps(failure, indent=2), encoding="utf-8")


def create_openapi_placeholder() -> None:
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (900, 500), color=(250, 250, 252))
    draw = ImageDraw.Draw(img)
    draw.rectangle([20, 20, 880, 480], outline=(200, 200, 210), width=2)
    draw.text((40, 40), "FastAPI OpenAPI — GET /docs", fill=(30, 30, 30))
    draw.text(
        (40, 90),
        "Run: docker compose up → http://localhost:8080/docs",
        fill=(80, 80, 100),
    )
    draw.text(
        (40, 140),
        "POST /tasks/submit  |  GET /tasks/{id}  |  GET /health",
        fill=(60, 90, 140),
    )
    img.save(ASSETS / "openapi-screenshot.png")


def main() -> None:
    _ensure_samples()
    results = generate_task_outputs()
    copy_image_assets(results["paths"])
    copy_pdf_assets(results["paths"]["pdf"])
    generate_chart(results["paths"]["summary"])
    write_json_assets(results)
    create_openapi_placeholder()
    print(f"Demo assets written to {ASSETS}")


if __name__ == "__main__":
    main()

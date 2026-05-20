"""Computationally heavy task functions executed by workers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
from PIL import Image
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ALLOWED_TASK_MODULES = frozenset({"queue_engine.tasks"})


def is_task_path_allowed(task_path: str) -> bool:
    if "." not in task_path:
        return False
    module_path, function_name = task_path.rsplit(".", 1)
    if not module_path or not function_name:
        return False
    return module_path in ALLOWED_TASK_MODULES


def resize_image(
    input_path: str,
    output_path: str,
    max_side: int = 800,
) -> dict[str, Any]:
    """Resize an image so its longest side equals max_side pixels."""
    source = Path(input_path)
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)

    with Image.open(source) as img:
        original_size = img.size
        img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        img.save(destination, optimize=True, quality=85)

    original_bytes = source.stat().st_size
    output_bytes = destination.stat().st_size
    return {
        "input_path": str(source),
        "output_path": str(destination),
        "original_dimensions": list(original_size),
        "output_dimensions": list(Image.open(destination).size),
        "original_bytes": original_bytes,
        "output_bytes": output_bytes,
        "bytes_saved": original_bytes - output_bytes,
    }


def generate_pdf_report(
    csv_path: str,
    output_path: str,
    title: str = "Dataset Summary Report",
) -> dict[str, Any]:
    """Build a PDF report with tabular statistics from a CSV file."""
    csv_file = Path(csv_path)
    pdf_file = Path(output_path)
    pdf_file.parent.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(csv_file)
    numeric = df.select_dtypes(include="number")
    summary = numeric.describe().round(2) if not numeric.empty else pd.DataFrame()

    doc = SimpleDocTemplate(str(pdf_file), pagesize=letter)
    styles = getSampleStyleSheet()
    story = [
        Paragraph(title, styles["Title"]),
        Spacer(1, 12),
        Paragraph(f"Rows: {len(df)} &nbsp;|&nbsp; Columns: {len(df.columns)}", styles["Normal"]),
        Spacer(1, 18),
    ]

    if not summary.empty:
        table_data = [[""] + [str(c) for c in summary.columns]]
        for index, row in summary.iterrows():
            table_data.append([str(index)] + [str(v) for v in row.tolist()])
        table = Table(table_data, hAlign="LEFT")
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a5f")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.HexColor("#f0f4f8")],
                    ),
                ]
            )
        )
        story.append(table)

    doc.build(story)
    return {
        "csv_path": str(csv_file),
        "output_path": str(pdf_file),
        "row_count": len(df),
        "column_count": len(df.columns),
        "pdf_bytes": pdf_file.stat().st_size,
    }


def crunch_dataset(
    csv_path: str,
    output_path: str,
) -> dict[str, Any]:
    """Aggregate CSV metrics and write a JSON summary."""
    csv_file = Path(csv_path)
    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(csv_file)
    numeric = df.select_dtypes(include="number")

    summary: dict[str, Any] = {
        "row_count": len(df),
        "column_count": len(df.columns),
        "columns": list(df.columns),
        "aggregates": {},
    }

    if not numeric.empty:
        for col in numeric.columns:
            series = numeric[col]
            summary["aggregates"][col] = {
                "mean": round(float(series.mean()), 4),
                "min": round(float(series.min()), 4),
                "max": round(float(series.max()), 4),
                "sum": round(float(series.sum()), 4),
            }

    out_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    summary["output_path"] = str(out_file)
    return summary


def fail_on_purpose(message: str = "Intentional failure for demo") -> None:
    """Raise an error to demonstrate FAILURE status and traceback capture."""
    raise RuntimeError(message)

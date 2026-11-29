import logging
import re
from pathlib import Path

import pdfplumber
from pdfplumber.page import Page
from PIL import Image
from pypdfium2 import PdfiumError


logger = logging.getLogger(__name__)
# Allow short gaps in a scanned line while looking for continuous strokes.
_DARK_RUN = re.compile(rb"\xff+(?:\x00{1,3}\xff+)*")


def parse_documents(docs_dir: Path) -> list[dict[str, str | int]]:
    """Parse documents using their paths relative to docs_dir as source names."""
    docs_dir = Path(docs_dir)
    records = []
    for path in sorted(docs_dir.rglob("*")):
        if not path.is_file():
            continue

        suffix = path.suffix.lower()
        doc_name = path.relative_to(docs_dir).as_posix()
        if suffix in {".md", ".txt"}:
            records.append({
                "doc_name": doc_name,
                "page": 1,
                "text": path.read_text(encoding="utf-8"),
            })
        elif suffix == ".pdf":
            records.extend(_parse_pdf(path, doc_name=doc_name))

    return records


def _parse_pdf(pdf_path: Path, *, doc_name: str | None = None) -> list[dict[str, str | int]]:
    doc_name = doc_name or pdf_path.name
    records = []

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            parts = []
            text = (page.extract_text() or "").strip()
            if text:
                parts.append(text)

            tables = page.extract_tables()
            if not tables and page.images and page.chars:
                tables = _extract_raster_tables(page)

            for table in tables:
                markdown = _table_to_markdown(table)
                if markdown:
                    parts.append(markdown)

            records.append({
                "doc_name": doc_name,
                "page": page.page_number,
                "text": "\n\n".join(parts),
            })

    return records


def _extract_raster_tables(page: Page) -> list[list[list[str | None]]]:
    """Find printed grids in images and read cells from the PDF text layer."""
    try:
        rendered = page.to_image(resolution=216)
    except (PdfiumError, OSError) as exc:
        logger.warning("Could not render PDF page %s for table extraction: %s", page.page_number, exc)
        return []

    grayscale = rendered.original.convert("L")
    horizontal = _raster_line_edges(
        grayscale.point(lambda value: 255 if value < 175 else 0), rendered.bbox, "h"
    )
    vertical = _raster_line_edges(
        grayscale.point(lambda value: 255 if value < 160 else 0), rendered.bbox, "v"
    )
    if len(horizontal) < 3 or len(vertical) < 3:
        return []

    settings = {
        "vertical_strategy": "explicit",
        "horizontal_strategy": "explicit",
        "explicit_vertical_lines": vertical,
        "explicit_horizontal_lines": horizontal,
        "snap_tolerance": 2,
        "join_x_tolerance": 10,
        "join_y_tolerance": 3,
        "intersection_tolerance": 2,
    }
    tables = []
    for candidate in page.find_tables(settings):
        row_count = len(candidate.rows)
        column_count = len(candidate.columns)
        if row_count < 2 or column_count < 2:
            continue
        # Reject irregular boxes that do not form a mostly complete grid.
        if len(candidate.cells) * 3 < row_count * column_count * 2:
            continue

        table = candidate.extract()
        populated_rows = sum(
            sum(bool(cell and cell.strip()) for cell in row) >= 2 for row in table
        )
        if populated_rows >= 2:
            tables.append(table)
    return tables


def _raster_line_edges(
    mask: Image.Image, bbox: tuple[float, float, float, float], orientation: str
) -> list[dict[str, str | float]]:
    # Transposing lets us scan vertical strokes with the same row loop.
    if orientation == "v":
        mask = mask.transpose(Image.Transpose.TRANSPOSE)

    width, height = mask.size
    pixels = mask.tobytes()
    x0, top, x1, bottom = bbox
    minimum_length = max(24, width // 12)
    edges = []

    for offset in range(height):
        scanline = pixels[offset * width:(offset + 1) * width]
        for run in _DARK_RUN.finditer(scanline):
            start, end = run.span()
            if end - start < minimum_length:
                continue

            if orientation == "h":
                left = x0 + start * (x1 - x0) / width
                right = x0 + end * (x1 - x0) / width
                y = top + offset * (bottom - top) / height
                edges.append({
                    "object_type": "rect_edge", "orientation": "h",
                    "x0": left, "x1": right, "top": y, "bottom": y,
                    "width": right - left,
                })
            else:
                x = x0 + offset * (x1 - x0) / height
                first = top + start * (bottom - top) / width
                last = top + end * (bottom - top) / width
                edges.append({
                    "object_type": "rect_edge", "orientation": "v",
                    "x0": x, "x1": x, "top": first, "bottom": last,
                    "height": last - first,
                })
    return edges


def _table_to_markdown(table: list[list[str | None]]) -> str:

    column_count = max((len(row) for row in table), default=0)
    if column_count ==0:
        return ""

    lines = []
    for row in table:
        cells = []
        for cell in row:
            text = "" if cell is None else cell
            text = " ".join(text.splitlines()).strip()
            text = text.replace("\\","\\\\").replace("|",r"\|")
            cells.append(text)

        cells.extend([""] * (column_count - len(cells)))
        lines.append("|" + "|".join(cells) + "|")

    separator = "|" + "|".join(["---"] * column_count) + "|"
    lines.insert(1,separator)
    return "\n".join(lines)

from pathlib import Path

import pytest
from PIL import Image

from dicom_converter.config import PdfExportConfig
from dicom_converter.exporters import ReportLabPdfExporter


def test_pdf_exporter_aspect_fits_tall_and_square_images(tmp_path: Path) -> None:
    tall = tmp_path / "tall.jpg"
    square = tmp_path / "square.jpg"
    Image.new("L", (100, 400), color=120).save(tall, format="JPEG")
    Image.new("L", (200, 200), color=180).save(square, format="JPEG")

    exporter = ReportLabPdfExporter(
        PdfExportConfig(output_dir=tmp_path / "pdf", filename="fit.pdf")
    )
    pdf_path = exporter.export([tall, square])

    data = pdf_path.read_bytes()
    assert data.startswith(b"%PDF-")
    assert b"/Count 2" in data


def test_pdf_exporter_grid_packs_multiple_images_per_page(tmp_path: Path) -> None:
    images: list[Path] = []
    for index in range(5):
        img_path = tmp_path / f"slice_{index}.jpg"
        Image.new("L", (64, 64), color=100 + index * 20).save(img_path, format="JPEG")
        images.append(img_path)

    exporter = ReportLabPdfExporter(
        PdfExportConfig(
            output_dir=tmp_path / "pdf",
            filename="grid.pdf",
            grid_cols=2,
            grid_rows=2,
        )
    )
    pdf_path = exporter.export(images)

    data = pdf_path.read_bytes()
    assert data.startswith(b"%PDF-")
    assert b"/Count 2" in data


def test_pdf_exporter_and_config_validation(tmp_path: Path) -> None:
    exporter = ReportLabPdfExporter(PdfExportConfig(output_dir=tmp_path / "pdf"))
    with pytest.raises(ValueError, match="without at least one image"):
        exporter.export([])

    with pytest.raises(ValueError, match="at least 1x1"):
        PdfExportConfig(grid_cols=0, grid_rows=2)

    with pytest.raises(ValueError, match="no printable space"):
        PdfExportConfig(page_width=100.0, margin=60.0)

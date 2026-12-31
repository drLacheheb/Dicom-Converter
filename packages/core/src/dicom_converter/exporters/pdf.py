from collections.abc import Sequence
from pathlib import Path

from PIL import Image
from reportlab.pdfgen import canvas

from dicom_converter.config import PathLike, PdfExportConfig


class ReportLabPdfExporter:
    def __init__(self, config: PdfExportConfig | None = None) -> None:
        self._config = config or PdfExportConfig()

    def export(self, image_paths: Sequence[PathLike]) -> Path:
        if not image_paths:
            raise ValueError("Cannot export a PDF without at least one image.")

        output_dir = self._config.output_dir
        if str(output_dir):
            output_dir.mkdir(parents=True, exist_ok=True)

        pdf_path = output_dir / self._config.filename
        page_w = self._config.page_width
        page_h = self._config.page_height
        margin = self._config.margin
        cols = self._config.grid_cols
        rows = self._config.grid_rows
        gap = self._config.cell_gap

        usable_w = page_w - (2.0 * margin) - ((cols - 1) * gap)
        usable_h = page_h - (2.0 * margin) - ((rows - 1) * gap)
        cell_w = usable_w / cols
        cell_h = usable_h / rows
        per_page = cols * rows

        pdf_canvas = canvas.Canvas(str(pdf_path), pagesize=(page_w, page_h))

        for page_start in range(0, len(image_paths), per_page):
            batch = image_paths[page_start : page_start + per_page]
            for slot, image_file in enumerate(batch):
                row = slot // cols
                col = slot % cols
                cell_x = margin + col * (cell_w + gap)
                cell_y = page_h - margin - (row + 1) * cell_h - row * gap

                image_path = Path(image_file)
                with Image.open(image_path) as image:
                    img_w, img_h = image.size

                scale = min(cell_w / img_w, cell_h / img_h)
                draw_w = img_w * scale
                draw_h = img_h * scale
                draw_x = cell_x + (cell_w - draw_w) / 2.0
                draw_y = cell_y + (cell_h - draw_h) / 2.0

                pdf_canvas.drawImage(
                    str(image_path),
                    draw_x,
                    draw_y,
                    width=draw_w,
                    height=draw_h,
                )
            pdf_canvas.showPage()

        pdf_canvas.save()
        return pdf_path

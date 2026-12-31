from dataclasses import dataclass
from pathlib import Path

PathLike = str | Path

DEFAULT_PAGE_WIDTH_PT = 612.0
DEFAULT_PAGE_HEIGHT_PT = 792.0
DEFAULT_PAGE_MARGIN_PT = 24.0
DEFAULT_CELL_GAP_PT = 8.0


@dataclass(frozen=True)
class ImageExportConfig:
    output_dir: Path = Path("./output_jpeg")
    image_format: str = "JPEG"
    file_extension: str = ".jpg"
    group_by_series: bool = True


@dataclass(frozen=True)
class PdfExportConfig:
    output_dir: Path = Path("./output_pdf")
    filename: str = "output.pdf"
    page_width: float = DEFAULT_PAGE_WIDTH_PT
    page_height: float = DEFAULT_PAGE_HEIGHT_PT
    margin: float = DEFAULT_PAGE_MARGIN_PT
    grid_cols: int = 1
    grid_rows: int = 1
    cell_gap: float = DEFAULT_CELL_GAP_PT

    def __post_init__(self) -> None:
        if self.page_width <= 0.0 or self.page_height <= 0.0:
            raise ValueError("Page dimensions must be positive.")
        if self.margin < 0.0:
            raise ValueError("Page margin must be non-negative.")
        if self.cell_gap < 0.0:
            raise ValueError("Cell gap must be non-negative.")
        if self.grid_cols < 1 or self.grid_rows < 1:
            raise ValueError("Grid dimensions must be at least 1x1.")
        usable_w = self.page_width - (2.0 * self.margin) - ((self.grid_cols - 1) * self.cell_gap)
        usable_h = self.page_height - (2.0 * self.margin) - ((self.grid_rows - 1) * self.cell_gap)
        if usable_w <= 0.0 or usable_h <= 0.0:
            raise ValueError("Margins and grid gaps leave no printable space on the page.")

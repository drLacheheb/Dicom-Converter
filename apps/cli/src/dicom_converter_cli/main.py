import argparse
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from dicom_converter import (
    CT_WINDOW_PRESETS,
    DEFAULT_PAGE_HEIGHT_PT,
    DEFAULT_PAGE_MARGIN_PT,
    DEFAULT_PAGE_WIDTH_PT,
    ConversionPipeline,
    DicomToImageConverter,
    DicomWindowingProcessor,
    DirectoryDicomDiscoverer,
    DocumentExporter,
    ImageExportConfig,
    LinearContrastProcessor,
    MetadataSeriesGrouper,
    PdfExportConfig,
    PixelProcessor,
    ReportLabPdfExporter,
)

DEFAULT_INPUT_DIR = Path("./input_dicom")
DEFAULT_OUTPUT_DIR = Path("./output_jpeg")
DEFAULT_CONTRAST_FACTOR = 1.5
DEFAULT_BRIGHTNESS_FACTOR = 50.0

FORMAT_SPECS: dict[str, tuple[str, str]] = {
    "jpeg": ("JPEG", ".jpg"),
    "png": ("PNG", ".png"),
}

WINDOW_CHOICES: tuple[str, ...] = ("auto", *sorted(CT_WINDOW_PRESETS), "linear")


@dataclass(frozen=True)
class CliArgs:
    input_dir: Path
    output_dir: Path
    image_format: str
    file_extension: str
    window: str
    window_center: float | None
    window_width: float | None
    contrast: float
    brightness: float
    extension: str | None
    group_by_series: bool
    pdf_path: Path | None
    grid_cols: int
    grid_rows: int
    margin: float
    page_width: float
    page_height: float


def parse_grid(value: str) -> tuple[int, int]:
    raw = value.strip().lower()
    parts = raw.split("x")
    if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
        raise argparse.ArgumentTypeError(
            f"Invalid grid '{value}'. Expected COLSxROWS such as 1x1 or 3x4."
        )
    cols, rows = int(parts[0]), int(parts[1])
    if cols < 1 or rows < 1:
        raise argparse.ArgumentTypeError("Grid columns and rows must be at least 1.")
    return cols, rows


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dicom-converter",
        description="Convert DICOM files to images and an optional PDF document.",
    )
    parser.add_argument(
        "-i",
        "--input",
        type=Path,
        default=DEFAULT_INPUT_DIR,
        help="Input directory containing DICOM files (default: ./input_dicom).",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Output directory for converted images (default: ./output_jpeg).",
    )
    parser.add_argument(
        "-f",
        "--format",
        choices=sorted(FORMAT_SPECS),
        default="jpeg",
        help="Output image format (default: jpeg).",
    )
    parser.add_argument(
        "-w",
        "--window",
        choices=WINDOW_CHOICES,
        default="auto",
        help="Pixel windowing mode or CT preset (default: auto).",
    )
    parser.add_argument(
        "--window-center",
        type=float,
        default=None,
        help="Custom Hounsfield window center (requires --window-width).",
    )
    parser.add_argument(
        "--window-width",
        type=float,
        default=None,
        help="Custom Hounsfield window width (requires --window-center).",
    )
    parser.add_argument(
        "--contrast",
        type=float,
        default=DEFAULT_CONTRAST_FACTOR,
        help="Linear contrast multiplier when --window linear is set (default: 1.5).",
    )
    parser.add_argument(
        "--brightness",
        type=float,
        default=DEFAULT_BRIGHTNESS_FACTOR,
        help="Linear brightness offset when --window linear is set (default: 50.0).",
    )
    parser.add_argument(
        "--extension",
        type=str,
        default=None,
        help="Restrict discovery to one file extension (default: detect by DICOM header).",
    )
    parser.add_argument(
        "--flat",
        action="store_true",
        help="Write all images into one flat folder instead of per-series subfolders.",
    )
    parser.add_argument(
        "--pdf",
        type=Path,
        default=None,
        help="Optional output PDF path (e.g. ./output_pdf/study.pdf).",
    )
    parser.add_argument(
        "--grid",
        type=parse_grid,
        default=(1, 1),
        help="PDF contact-sheet grid as COLSxROWS (e.g. 1x1, 2x2, 3x4; default: 1x1).",
    )
    parser.add_argument(
        "--margin",
        type=float,
        default=DEFAULT_PAGE_MARGIN_PT,
        help="PDF page margin in points (default: 24.0).",
    )
    parser.add_argument(
        "--page-width",
        type=float,
        default=DEFAULT_PAGE_WIDTH_PT,
        help="PDF page width in points (default: 612.0).",
    )
    parser.add_argument(
        "--page-height",
        type=float,
        default=DEFAULT_PAGE_HEIGHT_PT,
        help="PDF page height in points (default: 792.0).",
    )
    return parser


def parse_args(argv: Sequence[str] | None = None) -> CliArgs:
    parser = build_parser()
    namespace = parser.parse_args(argv)
    if (namespace.window_center is None) != (namespace.window_width is None):
        parser.error("--window-center and --window-width must be provided together.")

    pillow_format, file_extension = FORMAT_SPECS[namespace.format]
    grid_cols, grid_rows = namespace.grid
    return CliArgs(
        input_dir=namespace.input,
        output_dir=namespace.output,
        image_format=pillow_format,
        file_extension=file_extension,
        window=namespace.window,
        window_center=namespace.window_center,
        window_width=namespace.window_width,
        contrast=namespace.contrast,
        brightness=namespace.brightness,
        extension=namespace.extension,
        group_by_series=not namespace.flat,
        pdf_path=namespace.pdf,
        grid_cols=grid_cols,
        grid_rows=grid_rows,
        margin=namespace.margin,
        page_width=namespace.page_width,
        page_height=namespace.page_height,
    )


def build_processor(args: CliArgs) -> PixelProcessor:
    if args.window_center is not None and args.window_width is not None:
        return DicomWindowingProcessor(
            window_center=args.window_center,
            window_width=args.window_width,
        )
    if args.window == "auto":
        return DicomWindowingProcessor()
    if args.window == "linear":
        return LinearContrastProcessor(
            contrast_factor=args.contrast,
            brightness_factor=args.brightness,
        )
    return DicomWindowingProcessor.from_preset(args.window)


def build_pipeline(args: CliArgs) -> ConversionPipeline:
    image_config = ImageExportConfig(
        output_dir=args.output_dir,
        image_format=args.image_format,
        file_extension=args.file_extension,
        group_by_series=args.group_by_series,
    )
    converter = DicomToImageConverter(
        pixel_processor=build_processor(args),
        image_format=image_config.image_format,
        file_extension=image_config.file_extension,
    )
    return ConversionPipeline(
        discoverer=DirectoryDicomDiscoverer(extension=args.extension),
        converter=converter,
        series_grouper=MetadataSeriesGrouper(),
    )


def run(
    args: CliArgs,
    pipeline: ConversionPipeline | None = None,
    exporter_factory: Callable[[PdfExportConfig], DocumentExporter] = ReportLabPdfExporter,
    output_fn: Callable[[str], None] = print,
) -> int:
    try:
        active_pipeline = pipeline or build_pipeline(args)
        result = active_pipeline.convert_directory(
            args.input_dir,
            args.output_dir,
            group_by_series=args.group_by_series,
        )
    except (OSError, ValueError) as exc:
        output_fn(f"Error occurred during DICOM conversion: {exc}")
        return 1

    if not result.dicom_files:
        output_fn(f"No DICOM image files found in {args.input_dir}.")
        return 1

    if result.series_results:
        output_fn(
            f"Converted {len(result.image_files)} DICOM slice(s) across "
            f"{len(result.series_results)} series to {args.image_format} in {args.output_dir}."
        )
    else:
        output_fn(
            f"Converted {len(result.image_files)} DICOM file(s) to "
            f"{args.image_format} in {args.output_dir}."
        )

    if result.skipped_files:
        output_fn(f"Skipped {len(result.skipped_files)} non-image DICOM file(s).")

    if args.pdf_path is None:
        return 0

    try:
        pdf_config = PdfExportConfig(
            output_dir=args.pdf_path.parent,
            filename=args.pdf_path.name,
            page_width=args.page_width,
            page_height=args.page_height,
            margin=args.margin,
            grid_cols=args.grid_cols,
            grid_rows=args.grid_rows,
        )
        exporter = exporter_factory(pdf_config)
        exported = active_pipeline.export_document(result, exporter)
    except (OSError, ValueError) as exc:
        output_fn(f"Error occurred during PDF conversion: {exc}")
        return 1

    output_fn(f"Exported PDF: {exported.exported_document}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    return run(parse_args(argv))

# DICOM Converter

A `uv` workspace containing a reusable DICOM conversion library and a command-line app.

## Workspace Layout
- `packages/core` (`dicom-converter-core`, import `dicom_converter`):
  - `config.py`: Frozen dataclasses for image and PDF export settings.
  - `protocols.py`: `Protocol` interfaces (`DicomDiscoverer`, `SeriesGrouper`, `PixelProcessor`, `DicomImageConverter`, `DocumentExporter`).
  - `pipeline.py`: High-level orchestrator depending only on protocols.
  - `discovery/`: DICOM header detection (`directory.py`) and series grouping with anatomical slice sorting (`series.py`).
  - `processors/`: DICOM modality and VOI windowing (`windowing.py`), clinical CT presets (`presets.py`), and linear scaling (`linear.py`).
  - `converters/`: DICOM reading and image writing (`image.py`).
  - `exporters/`: Aspect-fitted and grid contact-sheet PDF exporter (`pdf.py`).
- `apps/cli` (`dicom-converter-cli`, command `dicom-converter`):
  - Flag-based CLI wiring `dicom_converter` components together.
- `tests/`: Split into `tests/core/` and `tests/cli/`.

## Installation
```bash
git clone https://github.com/drLacheheb/Dicom-Converter.git
cd Dicom-Converter
uv sync
```

## CLI Usage
Convert DICOM files (including extensionless and compressed scans) using automatic DICOM windowing and per-series folders:

```bash
uv run dicom-converter --input ./input_dicom --output ./output_jpeg
```

Apply a clinical CT window preset (`brain`, `subdural`, `bone`, `lung`, `soft-tissue`, `abdomen`, `liver`) and build a 3x4 PDF contact sheet:

```bash
uv run dicom-converter \
  --input ./input_dicom \
  --output ./output_png \
  --format png \
  --window brain \
  --pdf ./output_pdf/brain.pdf \
  --grid 3x4
```

Use a custom Hounsfield window:

```bash
uv run dicom-converter \
  --input ./input_dicom \
  --output ./output_jpeg \
  --window-center 40 \
  --window-width 80
```

See all options:

```bash
uv run dicom-converter --help
```

## Library Usage
```python
from pathlib import Path
from dicom_converter import (
    ConversionPipeline,
    DicomToImageConverter,
    DicomWindowingProcessor,
    DirectoryDicomDiscoverer,
    MetadataSeriesGrouper,
    PdfExportConfig,
    ReportLabPdfExporter,
)

pipeline = ConversionPipeline(
    discoverer=DirectoryDicomDiscoverer(),
    converter=DicomToImageConverter(DicomWindowingProcessor.from_preset("brain")),
    series_grouper=MetadataSeriesGrouper(),
)
result = pipeline.convert_directory(Path("./input_dicom"), Path("./output_jpeg"))
pipeline.export_document(
    result,
    ReportLabPdfExporter(PdfExportConfig(grid_cols=3, grid_rows=4)),
)
```

## Development
```bash
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest
```

## License
Give the repository a star on GitHub and use it as you like.

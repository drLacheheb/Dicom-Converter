from collections.abc import Sequence
from pathlib import Path

import pytest

from dicom_converter.config import PathLike, PdfExportConfig
from dicom_converter.pipeline import ConversionPipeline
from dicom_converter.processors import DicomWindowingProcessor, LinearContrastProcessor
from dicom_converter_cli.main import build_processor, parse_args, parse_grid, run


class _StubDiscoverer:
    def __init__(self, files: list[Path]) -> None:
        self._files = files

    def discover(self, directory: PathLike) -> list[Path]:
        return list(self._files)


class _StubConverter:
    def convert(
        self,
        dcm_path: PathLike,
        output_dir: PathLike,
        output_stem: str | None = None,
    ) -> Path:
        stem = output_stem if output_stem is not None else Path(dcm_path).stem
        return Path(output_dir) / f"{stem}.jpg"


class _StubExporter:
    def __init__(self, config: PdfExportConfig) -> None:
        self.config = config

    def export(self, image_paths: Sequence[PathLike]) -> Path:
        return self.config.output_dir / self.config.filename


def test_parse_args_maps_window_grid_and_format_flags(tmp_path: Path) -> None:
    args = parse_args(
        [
            "--input",
            str(tmp_path / "in"),
            "--output",
            str(tmp_path / "out"),
            "--format",
            "png",
            "--window",
            "brain",
            "--flat",
            "--extension",
            ".dcm",
            "--pdf",
            str(tmp_path / "study.pdf"),
            "--grid",
            "3x4",
            "--margin",
            "18",
        ]
    )

    assert args.input_dir == tmp_path / "in"
    assert args.output_dir == tmp_path / "out"
    assert args.image_format == "PNG"
    assert args.file_extension == ".png"
    assert args.window == "brain"
    assert args.group_by_series is False
    assert args.extension == ".dcm"
    assert args.pdf_path == tmp_path / "study.pdf"
    assert (args.grid_cols, args.grid_rows) == (3, 4)
    assert args.margin == 18.0


def test_build_processor_handles_auto_preset_custom_and_linear() -> None:
    assert build_processor(parse_args([])) == DicomWindowingProcessor()
    assert build_processor(parse_args(["--window", "bone"])) == DicomWindowingProcessor(
        window_center=300.0,
        window_width=1500.0,
    )
    assert build_processor(
        parse_args(["--window-center", "50", "--window-width", "350"])
    ) == DicomWindowingProcessor(window_center=50.0, window_width=350.0)
    assert build_processor(
        parse_args(["--window", "linear", "--contrast", "2.0", "--brightness", "10"])
    ) == LinearContrastProcessor(contrast_factor=2.0, brightness_factor=10.0)


def test_parse_args_rejects_invalid_grid_and_partial_window() -> None:
    with pytest.raises(Exception):
        parse_grid("bad")
    with pytest.raises(SystemExit):
        parse_args(["--window-center", "40"])


def test_cli_run_converts_and_exports_grid_pdf(tmp_path: Path) -> None:
    pipeline = ConversionPipeline(
        discoverer=_StubDiscoverer([tmp_path / "slice1.dcm"]),
        converter=_StubConverter(),
    )
    args = parse_args(
        [
            "--input",
            str(tmp_path),
            "--output",
            str(tmp_path / "jpg"),
            "--pdf",
            str(tmp_path / "pdf" / "scan.pdf"),
            "--grid",
            "2x3",
        ]
    )
    created_configs: list[PdfExportConfig] = []

    def _capture_exporter(config: PdfExportConfig) -> _StubExporter:
        created_configs.append(config)
        return _StubExporter(config)

    messages: list[str] = []
    exit_code = run(
        args,
        pipeline=pipeline,
        exporter_factory=_capture_exporter,
        output_fn=messages.append,
    )

    assert exit_code == 0
    assert created_configs[0].grid_cols == 2
    assert created_configs[0].grid_rows == 3
    assert any(str(tmp_path / "pdf" / "scan.pdf") in msg for msg in messages)


def test_cli_run_returns_nonzero_when_no_dicom_files_found(tmp_path: Path) -> None:
    pipeline = ConversionPipeline(
        discoverer=_StubDiscoverer([]),
        converter=_StubConverter(),
    )
    args = parse_args(["--input", str(tmp_path)])
    messages: list[str] = []

    exit_code = run(args, pipeline=pipeline, output_fn=messages.append)

    assert exit_code == 1
    assert messages == [f"No DICOM image files found in {tmp_path}."]

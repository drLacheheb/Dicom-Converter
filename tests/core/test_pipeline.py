from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from dicom_converter.config import PathLike, PdfExportConfig
from dicom_converter.converters import DicomToImageConverter
from dicom_converter.discovery import DirectoryDicomDiscoverer, MetadataSeriesGrouper
from dicom_converter.pipeline import ConversionPipeline
from dicom_converter.processors import DicomWindowingProcessor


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
        self._config = config
        self.received_images: list[Path] = []

    def export(self, image_paths: Sequence[PathLike]) -> Path:
        self.received_images = [Path(path) for path in image_paths]
        return self._config.output_dir / self._config.filename


def test_pipeline_orchestrates_protocols_without_concrete_io(tmp_path: Path) -> None:
    dicom_files = [tmp_path / "a.dcm", tmp_path / "b.dcm"]
    pipeline = ConversionPipeline(
        discoverer=_StubDiscoverer(dicom_files),
        converter=_StubConverter(),
    )

    result = pipeline.convert_directory(tmp_path, tmp_path / "jpg")
    assert result.dicom_files == tuple(dicom_files)
    assert result.image_files == (tmp_path / "jpg" / "a.jpg", tmp_path / "jpg" / "b.jpg")
    assert result.exported_document is None

    exporter = _StubExporter(PdfExportConfig(output_dir=tmp_path / "pdf", filename="out.pdf"))
    exported = pipeline.export_document(result, exporter)
    assert exported.exported_document == tmp_path / "pdf" / "out.pdf"
    assert exporter.received_images == list(result.image_files)


def test_pipeline_groups_series_prevents_collisions_and_skips_non_images(
    tmp_path: Path,
    write_dicom: Any,
) -> None:
    pixels = np.linspace(0, 1000, 16 * 16, dtype=np.uint16).reshape(16, 16)
    in_dir = tmp_path / "input"
    write_dicom(
        in_dir / "head" / "IM0001.dcm",
        pixels,
        series_uid="1.2.4",
        series_number=4,
        series_description="Head",
        instance_number=2,
    )
    write_dicom(
        in_dir / "head" / "IM0002.dcm",
        pixels,
        series_uid="1.2.4",
        series_number=4,
        series_description="Head",
        instance_number=1,
    )
    write_dicom(
        in_dir / "body" / "IM0001.dcm",
        pixels,
        series_uid="1.2.8",
        series_number=8,
        series_description="Body",
        instance_number=1,
    )
    sr_file = write_dicom(in_dir / "report_sr.dcm", pixels=None)

    pipeline = ConversionPipeline(
        discoverer=DirectoryDicomDiscoverer(),
        converter=DicomToImageConverter(DicomWindowingProcessor()),
        series_grouper=MetadataSeriesGrouper(),
    )

    out_grouped = tmp_path / "out_grouped"
    result = pipeline.convert_directory(in_dir, out_grouped, group_by_series=True)
    assert len(result.series_results) == 2
    assert len(result.image_files) == 3
    assert result.skipped_files == (sr_file,)
    assert [p.relative_to(out_grouped).as_posix() for p in result.image_files] == [
        "S04_Head/0001_IM0002.jpg",
        "S04_Head/0002_IM0001.jpg",
        "S08_Body/0001_IM0001.jpg",
    ]

    out_flat = tmp_path / "out_flat"
    flat_result = pipeline.convert_directory(in_dir, out_flat, group_by_series=False)
    assert [p.name for p in flat_result.image_files] == [
        "S04_Head_0001_IM0002.jpg",
        "S04_Head_0002_IM0001.jpg",
        "S08_Body_0001_IM0001.jpg",
    ]

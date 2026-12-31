from dataclasses import dataclass
from pathlib import Path

from dicom_converter.config import PathLike
from dicom_converter.discovery.series import DicomSeries
from dicom_converter.protocols import (
    DicomDiscoverer,
    DicomImageConverter,
    DocumentExporter,
    SeriesGrouper,
)


@dataclass(frozen=True)
class SeriesConversionResult:
    series: DicomSeries
    image_files: tuple[Path, ...]


@dataclass(frozen=True)
class ConversionResult:
    dicom_files: tuple[Path, ...]
    image_files: tuple[Path, ...]
    series_results: tuple[SeriesConversionResult, ...] = ()
    skipped_files: tuple[Path, ...] = ()
    exported_document: Path | None = None


class ConversionPipeline:
    def __init__(
        self,
        discoverer: DicomDiscoverer,
        converter: DicomImageConverter,
        series_grouper: SeriesGrouper | None = None,
    ) -> None:
        self._discoverer = discoverer
        self._converter = converter
        self._series_grouper = series_grouper

    def convert_directory(
        self,
        input_dir: PathLike,
        image_output_dir: PathLike,
        group_by_series: bool = True,
    ) -> ConversionResult:
        discovered = self._discoverer.discover(input_dir)
        base_output = Path(image_output_dir)

        if self._series_grouper is None:
            image_files = tuple(
                self._converter.convert(dcm_file, base_output) for dcm_file in discovered
            )
            return ConversionResult(
                dicom_files=tuple(discovered),
                image_files=image_files,
            )

        series_list = self._series_grouper.group(discovered)
        included_paths: set[Path] = set()
        ordered_dicoms: list[Path] = []
        ordered_images: list[Path] = []
        series_results: list[SeriesConversionResult] = []

        for series in series_list:
            series_dir = base_output / series.folder_name if group_by_series else base_output
            series_images: list[Path] = []
            for index, dcm_file in enumerate(series.slices, start=1):
                included_paths.add(dcm_file)
                ordered_dicoms.append(dcm_file)
                stem_base = dcm_file.stem if dcm_file.stem else dcm_file.name
                output_stem = (
                    f"{index:04d}_{stem_base}"
                    if group_by_series
                    else f"{series.folder_name}_{index:04d}_{stem_base}"
                )
                image_path = self._converter.convert(
                    dcm_file,
                    series_dir,
                    output_stem=output_stem,
                )
                series_images.append(image_path)
                ordered_images.append(image_path)

            series_results.append(
                SeriesConversionResult(series=series, image_files=tuple(series_images))
            )

        skipped = tuple(path for path in discovered if path not in included_paths)
        return ConversionResult(
            dicom_files=tuple(ordered_dicoms),
            image_files=tuple(ordered_images),
            series_results=tuple(series_results),
            skipped_files=skipped,
        )

    def export_document(
        self,
        result: ConversionResult,
        exporter: DocumentExporter,
    ) -> ConversionResult:
        exported_path = exporter.export(result.image_files)
        return ConversionResult(
            dicom_files=result.dicom_files,
            image_files=result.image_files,
            series_results=result.series_results,
            skipped_files=result.skipped_files,
            exported_document=exported_path,
        )

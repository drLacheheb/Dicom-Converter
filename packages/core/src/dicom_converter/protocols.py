from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

import numpy as np
from numpy.typing import NDArray
from pydicom.dataset import Dataset

from dicom_converter.config import PathLike
from dicom_converter.discovery.series import DicomSeries


class DicomDiscoverer(Protocol):
    def discover(self, directory: PathLike) -> list[Path]: ...


class SeriesGrouper(Protocol):
    def group(self, dicom_paths: Sequence[PathLike]) -> list[DicomSeries]: ...


class PixelProcessor(Protocol):
    def process(self, dataset: Dataset) -> NDArray[np.uint8]: ...


class DicomImageConverter(Protocol):
    def convert(
        self,
        dcm_path: PathLike,
        output_dir: PathLike,
        output_stem: str | None = None,
    ) -> Path: ...


class DocumentExporter(Protocol):
    def export(self, image_paths: Sequence[PathLike]) -> Path: ...

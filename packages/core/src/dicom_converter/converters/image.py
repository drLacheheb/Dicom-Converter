from pathlib import Path

import pydicom
from PIL import Image

from dicom_converter.config import PathLike
from dicom_converter.protocols import PixelProcessor


class DicomToImageConverter:
    def __init__(
        self,
        pixel_processor: PixelProcessor,
        image_format: str = "JPEG",
        file_extension: str = ".jpg",
    ) -> None:
        self._pixel_processor = pixel_processor
        self._image_format = image_format
        self._file_extension = (
            file_extension if file_extension.startswith(".") else f".{file_extension}"
        )

    def convert(
        self,
        dcm_path: PathLike,
        output_dir: PathLike,
        output_stem: str | None = None,
    ) -> Path:
        source = Path(dcm_path)
        target_dir = Path(output_dir)
        target_dir.mkdir(parents=True, exist_ok=True)

        dataset = pydicom.dcmread(source)
        if "PixelData" not in dataset:
            raise ValueError(f"DICOM file contains no pixel data: {source}")

        pixels = self._pixel_processor.process(dataset)
        image = Image.fromarray(pixels)
        stem = output_stem if output_stem is not None else source.stem
        output_path = target_dir / f"{stem}{self._file_extension}"
        image.save(output_path, format=self._image_format)
        return output_path

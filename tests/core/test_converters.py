import io
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from numpy.typing import NDArray
from PIL import Image
from pydicom.dataset import Dataset, FileDataset, FileMetaDataset
from pydicom.encaps import encapsulate
from pydicom.uid import UID, JPEG2000Lossless, generate_uid

from dicom_converter.converters import DicomToImageConverter
from dicom_converter.processors import DicomWindowingProcessor, LinearContrastProcessor


class _ConstantPixelProcessor:
    def process(self, dataset: Dataset) -> NDArray[np.uint8]:
        return np.full((int(dataset.Rows), int(dataset.Columns)), 128, dtype=np.uint8)


def test_converter_writes_jpeg_with_custom_stem(tmp_path: Path, write_dicom: Any) -> None:
    gradient = np.linspace(0, 200, 64 * 64, dtype=np.uint16).reshape(64, 64)
    dcm_file = write_dicom(tmp_path / "slice_01.DCM", gradient)

    converter = DicomToImageConverter(pixel_processor=LinearContrastProcessor())
    jpg_path = converter.convert(dcm_file, tmp_path / "jpg", output_stem="0001_slice_01")

    assert jpg_path == tmp_path / "jpg" / "0001_slice_01.jpg"
    assert jpg_path.exists() and jpg_path.stat().st_size > 0


def test_converter_supports_pluggable_processor_and_png(
    tmp_path: Path,
    write_dicom: Any,
) -> None:
    pixels = np.zeros((32, 32), dtype=np.uint16)
    dcm_file = write_dicom(tmp_path / "slice.dcm", pixels)

    converter = DicomToImageConverter(
        pixel_processor=_ConstantPixelProcessor(),
        image_format="PNG",
        file_extension=".png",
    )
    png_path = converter.convert(dcm_file, tmp_path / "png")

    assert png_path.name == "slice.png"
    assert png_path.read_bytes().startswith(b"\x89PNG")


def test_converter_decodes_jpeg2000_compressed_dicom(tmp_path: Path) -> None:
    raw = np.linspace(0, 255, 32 * 32, dtype=np.uint8).reshape(32, 32)
    encoded_buffer = io.BytesIO()
    Image.fromarray(raw).save(encoded_buffer, format="JPEG2000", irreversible=False)

    dcm_path = tmp_path / "compressed.dcm"
    file_meta = FileMetaDataset()
    file_meta.MediaStorageSOPClassUID = UID("1.2.840.10008.5.1.4.1.1.2")
    file_meta.MediaStorageSOPInstanceUID = generate_uid()
    file_meta.TransferSyntaxUID = JPEG2000Lossless

    dataset = FileDataset(str(dcm_path), {}, file_meta=file_meta, preamble=b"\0" * 128)
    dataset.Rows, dataset.Columns = 32, 32
    dataset.SamplesPerPixel = 1
    dataset.PhotometricInterpretation = "MONOCHROME2"
    dataset.BitsAllocated = 8
    dataset.BitsStored = 8
    dataset.HighBit = 7
    dataset.PixelRepresentation = 0
    dataset.PixelData = encapsulate([encoded_buffer.getvalue()])
    dataset.save_as(dcm_path, enforce_file_format=True)

    converter = DicomToImageConverter(
        pixel_processor=DicomWindowingProcessor(),
        image_format="PNG",
        file_extension=".png",
    )
    out_path = converter.convert(dcm_path, tmp_path / "out")

    with Image.open(out_path) as converted:
        assert converted.size == (32, 32)


def test_converter_raises_on_pixel_less_dicom(tmp_path: Path, write_dicom: Any) -> None:
    dcm_file = write_dicom(tmp_path / "no_pixels.dcm", pixels=None)
    converter = DicomToImageConverter(pixel_processor=DicomWindowingProcessor())

    with pytest.raises(ValueError, match="no pixel data"):
        converter.convert(dcm_file, tmp_path / "out")

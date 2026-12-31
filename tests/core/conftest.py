from pathlib import Path
from typing import Protocol

import numpy as np
import pytest
from numpy.typing import NDArray
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import UID, ExplicitVRLittleEndian, generate_uid


class DicomWriter(Protocol):
    def __call__(
        self,
        path: Path,
        pixels: NDArray[np.uint16] | NDArray[np.uint8] | None = None,
        *,
        series_uid: str | None = None,
        series_number: int | None = None,
        series_description: str | None = None,
        instance_number: int | None = None,
        slice_location: float | None = None,
        z_position: float | None = None,
        rescale_slope: float | None = None,
        rescale_intercept: float | None = None,
        window_center: float | list[float] | None = None,
        window_width: float | list[float] | None = None,
        photometric: str = "MONOCHROME2",
        sop_class_uid: str = "1.2.840.10008.5.1.4.1.1.2",
    ) -> Path: ...


@pytest.fixture
def write_dicom() -> DicomWriter:
    def _write(
        path: Path,
        pixels: NDArray[np.uint16] | NDArray[np.uint8] | None = None,
        *,
        series_uid: str | None = None,
        series_number: int | None = None,
        series_description: str | None = None,
        instance_number: int | None = None,
        slice_location: float | None = None,
        z_position: float | None = None,
        rescale_slope: float | None = None,
        rescale_intercept: float | None = None,
        window_center: float | list[float] | None = None,
        window_width: float | list[float] | None = None,
        photometric: str = "MONOCHROME2",
        sop_class_uid: str = "1.2.840.10008.5.1.4.1.1.2",
    ) -> Path:
        file_meta = FileMetaDataset()
        file_meta.MediaStorageSOPClassUID = UID(sop_class_uid)
        file_meta.MediaStorageSOPInstanceUID = generate_uid()
        file_meta.TransferSyntaxUID = ExplicitVRLittleEndian

        dataset = FileDataset(str(path), {}, file_meta=file_meta, preamble=b"\0" * 128)
        dataset.SeriesInstanceUID = UID(series_uid) if series_uid else generate_uid()
        if series_number is not None:
            dataset.SeriesNumber = series_number
        if series_description is not None:
            dataset.SeriesDescription = series_description
        if instance_number is not None:
            dataset.InstanceNumber = instance_number
        if slice_location is not None:
            dataset.SliceLocation = slice_location
        if z_position is not None:
            dataset.ImagePositionPatient = [0.0, 0.0, z_position]
        if rescale_slope is not None:
            dataset.RescaleSlope = rescale_slope
        if rescale_intercept is not None:
            dataset.RescaleIntercept = rescale_intercept
        if window_center is not None:
            dataset.WindowCenter = window_center
        if window_width is not None:
            dataset.WindowWidth = window_width

        if pixels is not None:
            if pixels.ndim == 3 and pixels.shape[-1] == 3:
                dataset.Rows, dataset.Columns = pixels.shape[0], pixels.shape[1]
                dataset.SamplesPerPixel = 3
                dataset.PlanarConfiguration = 0
                dataset.PhotometricInterpretation = "RGB"
                dataset.BitsAllocated = 8
                dataset.BitsStored = 8
                dataset.HighBit = 7
                dataset.PixelRepresentation = 0
                dataset.PixelData = pixels.astype(np.uint8).tobytes()
            elif pixels.ndim == 3:
                dataset.NumberOfFrames = pixels.shape[0]
                dataset.Rows, dataset.Columns = pixels.shape[1], pixels.shape[2]
                dataset.SamplesPerPixel = 1
                dataset.PhotometricInterpretation = photometric
                dataset.BitsAllocated = 16
                dataset.BitsStored = 12
                dataset.HighBit = 11
                dataset.PixelRepresentation = 0
                dataset.PixelData = pixels.astype(np.uint16).tobytes()
            else:
                dataset.Rows, dataset.Columns = pixels.shape
                dataset.SamplesPerPixel = 1
                dataset.PhotometricInterpretation = photometric
                if pixels.dtype == np.uint8:
                    dataset.BitsAllocated = 8
                    dataset.BitsStored = 8
                    dataset.HighBit = 7
                else:
                    dataset.BitsAllocated = 16
                    dataset.BitsStored = 12
                    dataset.HighBit = 11
                dataset.PixelRepresentation = 0
                dataset.PixelData = pixels.tobytes()

        path.parent.mkdir(parents=True, exist_ok=True)
        dataset.save_as(path, enforce_file_format=True)
        return path

    return _write

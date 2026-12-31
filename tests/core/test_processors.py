from pathlib import Path
from typing import Any

import numpy as np
import pydicom
import pytest

from dicom_converter.processors import (
    DicomWindowingProcessor,
    LinearContrastProcessor,
    get_window_preset,
)


def test_linear_processor_scales_to_uint8(tmp_path: Path, write_dicom: Any) -> None:
    gradient = np.linspace(0, 200, 16 * 16, dtype=np.uint16).reshape(16, 16)
    dcm_path = write_dicom(tmp_path / "gradient.dcm", gradient)

    result = LinearContrastProcessor(contrast_factor=1.0, brightness_factor=0.0).process(
        pydicom.dcmread(dcm_path)
    )

    assert result.dtype == np.uint8
    assert result.shape == (16, 16)
    assert int(result.max()) == 255


def test_linear_processor_handles_all_zero_pixels(tmp_path: Path, write_dicom: Any) -> None:
    zeros = np.zeros((16, 16), dtype=np.uint16)
    dcm_path = write_dicom(tmp_path / "zeros.dcm", zeros)

    result = LinearContrastProcessor(contrast_factor=1.0, brightness_factor=0.0).process(
        pydicom.dcmread(dcm_path)
    )

    assert result.dtype == np.uint8
    assert int(result.max()) == 0


def test_windowing_processor_applies_ct_hounsfield_window(
    tmp_path: Path,
    write_dicom: Any,
) -> None:
    raw = np.array([[0, 1024, 1064, 1104, 2048]], dtype=np.uint16)
    dcm_path = write_dicom(
        tmp_path / "ct_brain.dcm",
        raw,
        rescale_slope=1.0,
        rescale_intercept=-1024.0,
        window_center=40.0,
        window_width=80.0,
    )

    result = DicomWindowingProcessor().process(pydicom.dcmread(dcm_path))
    assert result.dtype == np.uint8
    assert result.tolist() == [[0, 0, 128, 255, 255]]


def test_windowing_processor_supports_presets_and_multivalue_windows(
    tmp_path: Path,
    write_dicom: Any,
) -> None:
    raw = np.array([[0, 424, 1024, 2024]], dtype=np.uint16)
    dcm_path = write_dicom(
        tmp_path / "ct_lung.dcm",
        raw,
        rescale_slope=1.0,
        rescale_intercept=-1024.0,
        window_center=[40.0, -600.0],
        window_width=[400.0, 1500.0],
    )

    dataset = pydicom.dcmread(dcm_path)
    lung = DicomWindowingProcessor.from_preset("lung").process(dataset)
    indexed = DicomWindowingProcessor(voi_lut_index=1).process(dataset)

    assert lung.tolist() == indexed.tolist()
    assert int(lung[0, 1]) == 128


def test_windowing_processor_inverts_monochrome1(tmp_path: Path, write_dicom: Any) -> None:
    raw = np.array([[0, 500, 1000]], dtype=np.uint16)
    dcm_path = write_dicom(tmp_path / "xray.dcm", raw, photometric="MONOCHROME1")

    result = DicomWindowingProcessor().process(pydicom.dcmread(dcm_path))
    assert result.tolist() == [[255, 128, 0]]


def test_windowing_processor_handles_rgb_and_multiframe(
    tmp_path: Path,
    write_dicom: Any,
) -> None:
    rgb = np.full((8, 8, 3), [10, 120, 240], dtype=np.uint8)
    rgb_path = write_dicom(tmp_path / "rgb.dcm", rgb)
    rgb_out = DicomWindowingProcessor().process(pydicom.dcmread(rgb_path))
    assert rgb_out.shape == (8, 8, 3)
    assert rgb_out[0, 0].tolist() == [10, 120, 240]

    frames = np.stack(
        [
            np.linspace(0, 1000, 64, dtype=np.uint16).reshape(8, 8),
            np.zeros((8, 8), dtype=np.uint16),
        ],
        axis=0,
    )
    multi_path = write_dicom(tmp_path / "multi.dcm", frames)
    multi_out = DicomWindowingProcessor().process(pydicom.dcmread(multi_path))
    assert multi_out.shape == (8, 8)
    assert int(multi_out.max()) == 255


def test_windowing_validation_errors() -> None:
    with pytest.raises(ValueError, match="Unknown window preset"):
        get_window_preset("nonexistent")
    with pytest.raises(ValueError, match="both be set"):
        DicomWindowingProcessor(window_center=40.0)
    with pytest.raises(ValueError, match="positive"):
        DicomWindowingProcessor(window_center=40.0, window_width=0.0)

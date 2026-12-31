from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray
from pydicom.dataset import Dataset
from pydicom.multival import MultiValue
from pydicom.pixels.processing import apply_modality_lut, apply_voi_lut, convert_color_space

from dicom_converter.processors.presets import get_window_preset


def _extract_float_value(raw: Any, index: int) -> float | None:
    if raw is None:
        return None
    if isinstance(raw, (MultiValue, list, tuple)):
        if not raw:
            return None
        safe_index = min(index, len(raw) - 1)
        return float(raw[safe_index])
    return float(raw)


def _apply_linear_window(
    pixels: NDArray[np.float64],
    center: float,
    width: float,
) -> NDArray[np.float64]:
    half_width = width / 2.0
    low = center - half_width
    high = center + half_width
    clipped = np.clip(pixels, low, high)
    return ((clipped - low) / width) * 255.0


def _minmax_scale(pixels: NDArray[np.float64]) -> NDArray[np.float64]:
    min_val = float(np.min(pixels))
    max_val = float(np.max(pixels))
    if max_val <= min_val:
        return np.zeros_like(pixels, dtype=np.float64)
    return ((pixels - min_val) / (max_val - min_val)) * 255.0


@dataclass(frozen=True)
class DicomWindowingProcessor:
    window_center: float | None = None
    window_width: float | None = None
    voi_lut_index: int = 0

    def __post_init__(self) -> None:
        has_center = self.window_center is not None
        has_width = self.window_width is not None
        if has_center != has_width:
            raise ValueError("window_center and window_width must both be set or both be None.")
        if self.window_width is not None and self.window_width <= 0.0:
            raise ValueError("window_width must be positive.")
        if self.voi_lut_index < 0:
            raise ValueError("voi_lut_index must be non-negative.")

    @classmethod
    def from_preset(cls, preset_name: str) -> "DicomWindowingProcessor":
        preset = get_window_preset(preset_name)
        return cls(window_center=preset.center, window_width=preset.width)

    def process(self, dataset: Dataset) -> NDArray[np.uint8]:
        raw_pixels = dataset.pixel_array
        photometric = str(getattr(dataset, "PhotometricInterpretation", "MONOCHROME2")).upper()
        samples_per_pixel = int(getattr(dataset, "SamplesPerPixel", 1))

        if samples_per_pixel >= 3 or (raw_pixels.ndim >= 3 and raw_pixels.shape[-1] in {3, 4}):
            color = raw_pixels[0] if raw_pixels.ndim == 4 else raw_pixels
            if photometric.startswith("YBR"):
                color = convert_color_space(color, photometric, "RGB")
            if color.dtype == np.uint8:
                return np.asarray(color, dtype=np.uint8)
            scaled = _minmax_scale(color.astype(np.float64))
            return np.clip(np.rint(scaled), 0.0, 255.0).astype(np.uint8)

        frame = raw_pixels[0] if raw_pixels.ndim == 3 else raw_pixels
        rescaled = np.asarray(apply_modality_lut(frame, dataset), dtype=np.float64)

        if self.window_center is not None and self.window_width is not None:
            normalized = _apply_linear_window(rescaled, self.window_center, self.window_width)
        elif "VOILUTSequence" in dataset:
            voi_pixels = np.asarray(
                apply_voi_lut(rescaled, dataset, index=self.voi_lut_index),
                dtype=np.float64,
            )
            normalized = _minmax_scale(voi_pixels)
        else:
            ds_center = _extract_float_value(
                getattr(dataset, "WindowCenter", None),
                self.voi_lut_index,
            )
            ds_width = _extract_float_value(
                getattr(dataset, "WindowWidth", None),
                self.voi_lut_index,
            )
            if ds_center is not None and ds_width is not None and ds_width > 0.0:
                normalized = _apply_linear_window(rescaled, ds_center, ds_width)
            else:
                normalized = _minmax_scale(rescaled)

        if photometric == "MONOCHROME1":
            normalized = 255.0 - normalized

        return np.clip(np.rint(normalized), 0.0, 255.0).astype(np.uint8)

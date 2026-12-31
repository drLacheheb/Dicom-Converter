from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from pydicom.dataset import Dataset


@dataclass(frozen=True)
class LinearContrastProcessor:
    contrast_factor: float = 1.0
    brightness_factor: float = 1.0

    def process(self, dataset: Dataset) -> NDArray[np.uint8]:
        pixel_array = dataset.pixel_array.astype(np.float64)
        pixel_array = pixel_array * self.contrast_factor + self.brightness_factor
        pixel_array = np.clip(pixel_array, 0.0, 255.0)

        max_value = float(np.max(pixel_array))
        if max_value > 0.0:
            pixel_array = (pixel_array / max_value) * 255.0

        return pixel_array.astype(np.uint8)

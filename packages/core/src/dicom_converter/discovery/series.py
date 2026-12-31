import re
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pydicom
from pydicom.dataset import Dataset
from pydicom.errors import InvalidDicomError

from dicom_converter.config import PathLike
from dicom_converter.discovery.directory import natural_sort_key

DICOMDIR_SOP_CLASS_UID = "1.2.840.10008.1.3.10"
_SAFE_FOLDER_RE = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass(frozen=True)
class DicomSeries:
    series_uid: str
    series_number: int | None
    description: str
    folder_name: str
    slices: tuple[Path, ...]


@dataclass(frozen=True)
class _SliceMetadata:
    path: Path
    series_uid: str
    series_number: int | None
    description: str
    instance_number: int | None
    slice_location: float | None
    z_position: float | None


def _safe_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _safe_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _extract_z_position(dataset: Dataset) -> float | None:
    position = getattr(dataset, "ImagePositionPatient", None)
    if position is None:
        return None
    try:
        if len(position) >= 3:
            return float(position[2])
    except (TypeError, ValueError):
        return None
    return None


def _has_image_metadata(dataset: Dataset) -> bool:
    file_meta = getattr(dataset, "file_meta", None)
    sop_class = str(getattr(file_meta, "MediaStorageSOPClassUID", ""))
    if sop_class == DICOMDIR_SOP_CLASS_UID:
        return False
    rows = _safe_int(getattr(dataset, "Rows", None))
    cols = _safe_int(getattr(dataset, "Columns", None))
    return rows is not None and cols is not None and rows > 0 and cols > 0


def _sanitize_folder_token(text: str) -> str:
    cleaned = _SAFE_FOLDER_RE.sub("_", text.strip()).strip("._-")
    return cleaned[:48]


def _build_folder_name(series_number: int | None, description: str, series_uid: str) -> str:
    parts: list[str] = []
    if series_number is not None:
        parts.append(f"S{series_number:02d}")
    clean_desc = _sanitize_folder_token(description)
    if clean_desc:
        parts.append(clean_desc)
    if not parts:
        uid_tail = _sanitize_folder_token(series_uid)[-12:] or "unknown"
        return f"series_{uid_tail}"
    return "_".join(parts)


_SliceSortKey = tuple[
    tuple[int, int],
    tuple[int, float],
    tuple[int, float],
    tuple[tuple[int, int | str], ...],
]


def _slice_sort_key(item: _SliceMetadata) -> _SliceSortKey:
    inst_key = (0, item.instance_number) if item.instance_number is not None else (1, 0)
    loc_key = (0, item.slice_location) if item.slice_location is not None else (1, 0.0)
    z_key = (0, item.z_position) if item.z_position is not None else (1, 0.0)
    return (inst_key, loc_key, z_key, natural_sort_key(item.path.name))


class MetadataSeriesGrouper:
    def group(self, dicom_paths: Sequence[PathLike]) -> list[DicomSeries]:
        grouped: dict[str, list[_SliceMetadata]] = defaultdict(list)

        for raw_path in dicom_paths:
            path = Path(raw_path)
            try:
                dataset = pydicom.dcmread(path, stop_before_pixels=True)
            except (InvalidDicomError, OSError):
                continue

            if not _has_image_metadata(dataset):
                continue

            series_uid = str(getattr(dataset, "SeriesInstanceUID", "") or path.parent)
            grouped[series_uid].append(
                _SliceMetadata(
                    path=path,
                    series_uid=series_uid,
                    series_number=_safe_int(getattr(dataset, "SeriesNumber", None)),
                    description=str(getattr(dataset, "SeriesDescription", "") or "").strip(),
                    instance_number=_safe_int(getattr(dataset, "InstanceNumber", None)),
                    slice_location=_safe_float(getattr(dataset, "SliceLocation", None)),
                    z_position=_extract_z_position(dataset),
                )
            )

        ordered_groups = sorted(
            grouped.items(),
            key=lambda entry: (
                (0, entry[1][0].series_number) if entry[1][0].series_number is not None else (1, 0),
                entry[1][0].description.lower(),
                entry[0],
            ),
        )

        used_names: dict[str, int] = {}
        series_list: list[DicomSeries] = []
        for series_uid, items in ordered_groups:
            sorted_items = sorted(items, key=_slice_sort_key)
            first = sorted_items[0]
            base_name = _build_folder_name(first.series_number, first.description, series_uid)
            count = used_names.get(base_name, 0) + 1
            used_names[base_name] = count
            folder_name = base_name if count == 1 else f"{base_name}_{count}"

            series_list.append(
                DicomSeries(
                    series_uid=series_uid,
                    series_number=first.series_number,
                    description=first.description,
                    folder_name=folder_name,
                    slices=tuple(item.path for item in sorted_items),
                )
            )

        return series_list

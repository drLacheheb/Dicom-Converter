from pathlib import Path
from typing import Any

import numpy as np

from dicom_converter.discovery import (
    DirectoryDicomDiscoverer,
    MetadataSeriesGrouper,
    discover_dicom_files,
)


def test_discover_detects_extensionless_and_natural_sorts(
    tmp_path: Path,
    write_dicom: Any,
) -> None:
    pixels = np.zeros((8, 8), dtype=np.uint16)
    slice_10 = write_dicom(tmp_path / "slice_10.dcm", pixels)
    slice_2 = write_dicom(tmp_path / "slice_2.DCM", pixels)
    extensionless = write_dicom(tmp_path / "series" / "IM00001", pixels)
    (tmp_path / "notes.txt").write_text("not dicom", encoding="utf-8")
    (tmp_path / "thumb.jpg").write_bytes(b"\xff\xd8\xff\xd9")

    found = discover_dicom_files(tmp_path)
    assert found == [extensionless, slice_2, slice_10]


def test_discover_missing_directory_returns_empty(tmp_path: Path) -> None:
    assert DirectoryDicomDiscoverer().discover(tmp_path / "missing") == []


def test_discover_supports_explicit_extension_filter(tmp_path: Path) -> None:
    target = tmp_path / "slice.ima"
    target.write_bytes(b"")
    (tmp_path / "other.dcm").write_bytes(b"")

    discoverer = DirectoryDicomDiscoverer(extension="ima")
    assert discoverer.discover(tmp_path) == [target]


def test_series_grouper_orders_by_instance_location_and_skips_non_images(
    tmp_path: Path,
    write_dicom: Any,
) -> None:
    pixels = np.zeros((8, 8), dtype=np.uint16)
    head_s2 = write_dicom(
        tmp_path / "z_file.dcm",
        pixels,
        series_uid="1.2.3.4",
        series_number=4,
        series_description="VOL Head 1.0 CE",
        instance_number=2,
    )
    head_s1 = write_dicom(
        tmp_path / "a_file.dcm",
        pixels,
        series_uid="1.2.3.4",
        series_number=4,
        series_description="VOL Head 1.0 CE",
        instance_number=1,
    )
    body_b = write_dicom(
        tmp_path / "body_2.dcm",
        pixels,
        series_uid="1.2.3.8",
        series_number=8,
        series_description="VOL Body 1.0 CE",
        z_position=20.0,
    )
    body_a = write_dicom(
        tmp_path / "body_1.dcm",
        pixels,
        series_uid="1.2.3.8",
        series_number=8,
        series_description="VOL Body 1.0 CE",
        z_position=-15.5,
    )
    dicomdir = write_dicom(
        tmp_path / "DICOMDIR",
        pixels=None,
        sop_class_uid="1.2.840.10008.1.3.10",
    )
    dose_sr = write_dicom(tmp_path / "dose_sr.dcm", pixels=None)

    series = MetadataSeriesGrouper().group(
        [body_b, head_s2, dicomdir, dose_sr, body_a, head_s1],
    )

    assert len(series) == 2
    assert series[0].folder_name == "S04_VOL_Head_1.0_CE"
    assert series[0].slices == (head_s1, head_s2)
    assert series[1].folder_name == "S08_VOL_Body_1.0_CE"
    assert series[1].slices == (body_a, body_b)


def test_series_grouper_disambiguates_duplicate_folder_names(
    tmp_path: Path,
    write_dicom: Any,
) -> None:
    pixels = np.zeros((8, 8), dtype=np.uint16)
    s1 = write_dicom(
        tmp_path / "a.dcm",
        pixels,
        series_uid="1.2.1",
        series_number=1,
        series_description="Scout",
    )
    s2 = write_dicom(
        tmp_path / "b.dcm",
        pixels,
        series_uid="1.2.2",
        series_number=1,
        series_description="Scout",
    )

    series = MetadataSeriesGrouper().group([s1, s2])
    assert [item.folder_name for item in series] == ["S01_Scout", "S01_Scout_2"]

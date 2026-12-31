import re
from pathlib import Path

from pydicom.misc import is_dicom

from dicom_converter.config import PathLike

_NATURAL_CHUNK_RE = re.compile(r"(\d+)")


def natural_sort_key(text: str) -> tuple[tuple[int, int | str], ...]:
    parts = _NATURAL_CHUNK_RE.split(text.lower())
    return tuple((0, int(part)) if part.isdigit() else (1, part) for part in parts if part)


class DirectoryDicomDiscoverer:
    def __init__(self, extension: str | None = None) -> None:
        if extension is None:
            self._extension: str | None = None
        else:
            normalized = extension if extension.startswith(".") else f".{extension}"
            self._extension = normalized.lower()

    def discover(self, directory: PathLike) -> list[Path]:
        root = Path(directory)
        if not root.exists():
            return []

        matched: list[Path] = []
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            if self._extension is not None:
                if path.suffix.lower() == self._extension:
                    matched.append(path)
            elif is_dicom(path):
                matched.append(path)

        return sorted(matched, key=lambda item: natural_sort_key(str(item)))


def discover_dicom_files(directory: PathLike, extension: str | None = None) -> list[Path]:
    return DirectoryDicomDiscoverer(extension=extension).discover(directory)
